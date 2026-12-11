from copy import deepcopy
from datetime import timezone

import httpx
import pytest

from app.database.cloudant import CloudantStore, CloudantSession, CloudantConflict
from app.database.records import list_records
from app.database.seed import seed_database
from app.models.db_models import Student, StudentAccount, LoginSession, Course, Skill, StudentProgress, MentorMessage
from app.models.schemas import StudentProgressCreate
from app.routers.auth import Registration, Credentials, register, login
from app.routers.progress import create_progress


class MemoryStore:
    def __init__(self):
        self.docs = {}
        self.seq = 0
    def get(self, key):
        return deepcopy(self.docs.get(key))
    def put(self, doc):
        key = doc['_id']
        current = self.docs.get(key)
        if current and doc.get('_rev') != current['_rev']:
            raise CloudantConflict()
        self.seq += 1
        rev = str(self.seq)
        self.docs[key] = {**deepcopy(doc), '_rev': rev}
        return rev
    def delete(self, key, rev):
        if self.docs[key]['_rev'] != rev:
            raise CloudantConflict()
        del self.docs[key]
    def list_docs(self, prefix):
        return [deepcopy(doc) for key, doc in sorted(self.docs.items()) if key.startswith(prefix)]
    def health(self):
        return {'db_name': 'learnmate'}


def test_cloudant_catalog_accounts_and_course_enrollment_persist():
    store = MemoryStore()
    with CloudantSession(store) as db:
        seed_database(db, include_demo=False)
        assert len(list_records(db, Course)) > 0
        assert len(list_records(db, Skill)) > 0
        assert list_records(db, Student) == []
        a = register(Registration(name='First Learner', email='first@example.com', password='test-password-123'), db)
        b = register(Registration(name='Second Learner', email='second@example.com', password='test-password-123'), db)
        course = list_records(db, Course)[0]
        enrolled = create_progress(StudentProgressCreate(student_id=a.student.id, course_id=course.id, task_id='enrollment'), db)
        assert enrolled.status == 'in_progress'
        assert create_progress(StudentProgressCreate(student_id=a.student.id, course_id=course.id, task_id='enrollment'), db).id == enrolled.id
        assert db.get(StudentAccount, a.student.id).password_hash != 'test-password-123'
        assert store.docs
    with CloudantSession(store) as restored:
        assert login(Credentials(email='FIRST@example.com', password='test-password-123'), restored).student.id == a.student.id
        assert len(list_records(restored, StudentProgress, {'student_id': a.student.id})) == 1
        assert list_records(restored, StudentProgress, {'student_id': b.student.id}) == []
        assert restored.get(Student, a.student.id).created_at.tzinfo is not None
        assert restored.get(Student, a.student.id).created_at.utcoffset() == timezone.utc.utcoffset(None)
        assert len(list_records(restored, LoginSession)) == 3


def test_cloudant_conflicting_email_cannot_create_duplicate():
    store = MemoryStore()
    one, two = CloudantSession(store), CloudantSession(store)
    one.add(Student(name='One', email='same@example.com'))
    two.add(Student(name='Two', email='SAME@example.com'))
    one.commit()
    with pytest.raises(CloudantConflict):
        two.commit()
    assert len(CloudantSession(store).list(Student)) == 1


def test_cloudant_revision_prevents_overwriting_changed_record():
    store = MemoryStore()
    with CloudantSession(store) as db:
        row = Student(name='Old', email='person@example.com')
        db.add(row); db.commit()
        key = row.id
    one, two = CloudantSession(store), CloudantSession(store)
    a, b = one.get(Student, key), two.get(Student, key)
    a.name = 'New'; one.commit()
    b.name = 'Stale'
    with pytest.raises(CloudantConflict):
        two.commit()
    assert CloudantSession(store).get(Student, key).name == 'New'


def test_cloudant_http_iam_and_document_operations():
    calls = []
    def handler(request):
        calls.append((request.method, request.url.path))
        if request.url.host == 'iam.cloud.ibm.com':
            assert b'apikey=test-key' in request.content
            return httpx.Response(200, json={'access_token': 'fake-token', 'expires_in': 3600})
        assert request.headers['Authorization'] == 'Bearer fake-token'
        if request.method == 'GET':
            return httpx.Response(200, json={'db_name': 'learnmate'})
        if request.method == 'PUT':
            return httpx.Response(201, json={'ok': True, 'rev': '1-abc'})
        return httpx.Response(200, json={'rows': []})
    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        store = CloudantStore('https://test-instance.cloudantnosqldb.appdomain.cloud', 'test-key', client=client)
        assert store.health()['db_name'] == 'learnmate'
        assert store.put({'_id': 'students:123', 'kind': 'students', 'data': {}}) == '1-abc'
        assert list(store.list_docs('students:')) == []
        assert len([path for _, path in calls if path == '/identity/token']) == 1
