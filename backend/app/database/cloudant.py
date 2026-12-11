from __future__ import annotations

import hashlib
import json
import re
import secrets
import threading
import time
from datetime import datetime
from typing import Any
from urllib.parse import quote, urlsplit

import httpx
from sqlalchemy import DateTime


class CloudantError(RuntimeError):
    def __init__(self, message='Cloud database is unavailable.', status=503):
        super().__init__(message)
        self.status = status


class CloudantConflict(CloudantError):
    def __init__(self):
        super().__init__('A record changed or already exists. Refresh and try again.', 409)


class CloudantStore:
    """IBM Cloudant JSON documents accessed with a scoped IBM IAM service key."""
    def __init__(self, url, api_key, database='learnmate', client=None):
        parsed = urlsplit(url)
        if (parsed.scheme != 'https' or not parsed.hostname or parsed.username or parsed.password
                or not (parsed.hostname.endswith('.cloudantnosqldb.appdomain.cloud') or parsed.hostname.endswith('.cloudant.com'))
                or parsed.path not in ('', '/') or parsed.query or parsed.fragment):
            raise RuntimeError('CLOUDANT_URL must be an IBM Cloudant HTTPS instance endpoint.')
        if not api_key or not re.fullmatch(r'[a-z][a-z0-9_$()+\-/]*', database or ''):
            raise RuntimeError('Configure the Cloudant service key and database name.')
        self.url = url.rstrip('/') + '/' + quote(database, safe='')
        self.api_key = api_key
        self.client = client or httpx.Client(timeout=20.0)
        self._token = ''
        self._expires = 0
        self._token_lock = threading.Lock()

    def _access_token(self, refresh=False):
        with self._token_lock:
            if self._token and self._expires > time.time() + 60 and not refresh:
                return self._token
            try:
                response = self.client.post('https://iam.cloud.ibm.com/identity/token', data={
                    'grant_type': 'urn:ibm:params:oauth:grant-type:apikey', 'apikey': self.api_key},
                    headers={'Accept': 'application/json'})
                response.raise_for_status()
                data = response.json()
                self._token = data['access_token']
                self._expires = time.time() + int(data.get('expires_in', 3600))
                return self._token
            except (httpx.HTTPError, KeyError, ValueError, TypeError):
                raise CloudantError('IBM Cloudant IAM authentication failed.') from None

    def _request(self, method, path='', *, missing=False, **kwargs):
        for attempt in range(5):
            try:
                response = self.client.request(method, self.url + path,
                    headers={'Authorization': 'Bearer ' + self._access_token(), 'Accept': 'application/json'}, **kwargs)
            except httpx.HTTPError:
                raise CloudantError() from None
            if response.status_code == 401 and attempt == 0:
                self._access_token(refresh=True)
                continue
            if response.status_code == 429 and attempt < 4:
                time.sleep(min(2.0, 0.3 * (2 ** attempt)))
                continue
            if response.status_code == 404 and missing:
                return None
            if response.status_code == 409:
                raise CloudantConflict()
            if response.status_code >= 400:
                raise CloudantError(f'IBM Cloudant request failed (HTTP {response.status_code}).')
            try:
                return response.json()
            except ValueError:
                raise CloudantError('IBM Cloudant returned an invalid response.') from None
        raise CloudantError('Cloudant Lite capacity is temporarily busy. Try again shortly.')

    def health(self):
        return self._request('GET')

    def get(self, key):
        return self._request('GET', '/' + quote(key, safe=''), missing=True)

    def put(self, doc):
        result = self._request('PUT', '/' + quote(doc['_id'], safe=''), json=doc)
        return result['rev']

    def delete(self, key, rev):
        return self._request('DELETE', '/' + quote(key, safe=''), params={'rev': rev})

    def list_docs(self, prefix):
        start = prefix
        skip = 0
        while True:
            result = self._request('POST', '/_all_docs', json={
                'include_docs': True, 'startkey': start, 'endkey': prefix + '\ufff0', 'limit': 100, 'skip': skip})
            rows = result.get('rows', [])
            for row in rows:
                if row.get('doc') and not row['doc'].get('_deleted'):
                    yield row['doc']
            if len(rows) < 100:
                break
            start = rows[-1]['key']
            skip = 1


_id_lock = threading.Lock()
_last_id = 0


def _new_id():
    global _last_id
    # Chronological, JSON-safe integers; random low bits reduce cross-process collisions.
    with _id_lock:
        value = (time.time_ns() // 1_000_000) * 1024 + secrets.randbelow(1024)
        _last_id = max(_last_id + 1, value)
        return _last_id


def _pk(model):
    return next(iter(model.__table__.primary_key.columns)).name


def _doc_id(model, pk):
    return f'{model.__tablename__}:{pk}'


def _data(obj):
    result = {}
    for column in obj.__table__.columns:
        value = getattr(obj, column.name)
        result[column.name] = value.isoformat() if isinstance(value, datetime) else value
    return result


def _unique_keys(obj, values):
    keys = {}
    for col in obj.__table__.columns:
        if col.unique and values.get(col.name) is not None:
            value = str(values[col.name]).lower() if col.name == 'email' else str(values[col.name])
            keys[col.name] = value
    if obj.__tablename__ == 'student_progress' and values.get('task_id') == 'enrollment':
        keys['enrollment'] = f"{values.get('student_id')}:{values.get('course_id')}"
    return {f'unique:{obj.__tablename__}:{name}:{hashlib.sha256(value.encode()).hexdigest()}' for name, value in keys.items()}


class CloudantSession:
    """Small unit-of-work for the existing app models; data lives in Cloudant, not SQLite."""
    def __init__(self, store):
        self.store = store
        self.rows = {}
        self.original = {}
        self.revisions = {}
        self.pending_deletes = set()

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.close()

    def ping(self):
        self.store.health()

    def add(self, obj):
        model = type(obj)
        key = _pk(model)
        if getattr(obj, key) is None and key == 'id':
            setattr(obj, key, _new_id())
        for col in model.__table__.columns:
            if getattr(obj, col.name) is None and col.default is not None:
                value = col.default.arg
                setattr(obj, col.name, value(None) if callable(value) else value)
        doc_id = _doc_id(model, getattr(obj, key))
        self.rows[doc_id] = obj
        self.original[doc_id] = None
        self.revisions[doc_id] = None

    def add_all(self, objects):
        for obj in objects:
            self.add(obj)

    def _load(self, model, doc):
        key = doc['_id']
        if key in self.rows:
            return self.rows[key]
        values = dict(doc['data'])
        for col in model.__table__.columns:
            if isinstance(col.type, DateTime) and isinstance(values.get(col.name), str):
                values[col.name] = datetime.fromisoformat(values[col.name])
        obj = model(**values)
        self.rows[key] = obj
        self.original[key] = dict(doc['data'])
        self.revisions[key] = doc['_rev']
        return obj

    def get(self, model, pk):
        key = _doc_id(model, pk)
        if key in self.pending_deletes:
            return None
        if key in self.rows:
            return self.rows[key]
        doc = self.store.get(key)
        return self._load(model, doc) if doc else None

    def list(self, model, filters=None, case_insensitive=(), sort=None, descending=False, skip=0, limit=None):
        # Exact lookups by a unique field use its reservation document instead of scanning user data.
        if filters and len(filters) == 1:
            field, value = next(iter(filters.items()))
            column = model.__table__.columns.get(field)
            if column is not None and column.unique and value is not None:
                normalized = str(value).lower() if field == 'email' else str(value)
                unique = f'unique:{model.__tablename__}:{field}:{hashlib.sha256(normalized.encode()).hexdigest()}'
                reservation = self.store.get(unique)
                if reservation and reservation.get('owner'):
                    document = self.store.get(reservation['owner'])
                    if document and document.get('kind') == model.__tablename__:
                        obj = self._load(model, document)
                        actual = getattr(obj, field)
                        equal = str(actual).casefold() == str(value).casefold() if field in case_insensitive else actual == value
                        if equal:
                            return [obj] if not skip and limit != 0 else []
                return []
        prefix = model.__tablename__ + ':'
        items = []
        for doc in self.store.list_docs(prefix):
            if doc.get('kind') == model.__tablename__ and doc['_id'] not in self.pending_deletes:
                items.append(self._load(model, doc))
        def matches(obj):
            for field, value in (filters or {}).items():
                actual = getattr(obj, field)
                if field in case_insensitive:
                    if str(actual).casefold() != str(value).casefold():
                        return False
                elif actual != value:
                    return False
            return True
        items = [obj for obj in items if matches(obj)]
        order = sort or _pk(model)
        items.sort(key=lambda obj: (getattr(obj, order) is None, getattr(obj, order)), reverse=descending)
        return items[skip:] if limit is None else items[skip:skip + limit]

    def flush(self):
        pass  # IDs/defaults are assigned on add; writes occur at commit.

    def refresh(self, obj):
        pass  # Cloudant PUT response supplies the current revision; the row is already current.

    def delete(self, obj):
        self.pending_deletes.add(_doc_id(type(obj), getattr(obj, _pk(type(obj)))))

    def _claim(self, key, owner):
        current = self.store.get(key)
        if current and current.get('owner') not in (None, owner):
            raise CloudantConflict()
        if current and current.get('owner') == owner:
            return False
        doc = {'_id': key, 'kind': 'unique', 'owner': owner}
        if current:
            doc['_rev'] = current['_rev']
        self.store.put(doc)
        return True

    def _release(self, key, owner):
        current = self.store.get(key)
        if current and current.get('owner') == owner:
            current['owner'] = None
            self.store.put(current)

    def commit(self):
        claimed = []
        inserted = []
        try:
            for key, obj in list(self.rows.items()):
                original = self.original[key]
                if key in self.pending_deletes:
                    if self.revisions[key]:
                        self.store.delete(key, self.revisions[key])
                        for unique in _unique_keys(obj, original or {}):
                            self._release(unique, key)
                    continue
                data = _data(obj)
                if data == original:
                    continue
                old_unique = _unique_keys(obj, original or {})
                new_unique = _unique_keys(obj, data)
                for unique in new_unique - old_unique:
                    if self._claim(unique, key):
                        claimed.append((unique, key))
                doc = {'_id': key, 'kind': obj.__tablename__, 'data': data}
                if self.revisions[key]:
                    doc['_rev'] = self.revisions[key]
                revision = self.store.put(doc)
                if original is None:
                    inserted.append((key, revision))
                self.revisions[key] = revision
                self.original[key] = data
                for unique in old_unique - new_unique:
                    self._release(unique, key)
        except CloudantError:
            # Compensate new rows from a failed multi-document write. Cloudant has no SQL transaction.
            for key, revision in reversed(inserted):
                try:
                    self.store.delete(key, revision)
                except CloudantError:
                    pass
            for unique, owner in reversed(claimed):
                try:
                    self._release(unique, owner)
                except CloudantError:
                    pass
            raise
        for key in self.pending_deletes:
            self.rows.pop(key, None)
            self.original.pop(key, None)
            self.revisions.pop(key, None)
        self.pending_deletes.clear()

    def rollback(self):
        self.close()

    def close(self):
        self.rows.clear()
        self.original.clear()
        self.revisions.clear()
        self.pending_deletes.clear()
