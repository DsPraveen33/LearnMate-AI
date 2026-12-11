import json
from fastapi.testclient import TestClient
from app.main import app
from app.database.session import get_db
from app.services.watsonx_service import get_watsonx_service


def test_real_accounts_and_persisted_data_are_isolated(db_session):
    def override_db():
        yield db_session
    app.dependency_overrides[get_db] = override_db
    class Mentor:
        def generate_json(self, instructions, context):
            return json.dumps({"reply": "## Explanation\n- Saved response"})
    app.dependency_overrides[get_watsonx_service] = lambda: Mentor()
    try:
        with TestClient(app) as c:
            def signup(name, email):
                res = c.post('/api/auth/register', json={'name':name,'email':email,'password':'sample-strong-password'})
                assert res.status_code == 201, res.text
                data = res.json(); return data['student']['id'], {'Authorization':'Bearer '+data['token']}
            a,ha=signup('First learner','first@example.com')
            b,hb=signup('Second learner','second@example.com')
            assert a != b
            assert c.get(f'/api/students/{a}').status_code == 401
            assert c.get(f'/api/students/{a}',headers=hb).status_code == 403
            assert c.get('/api/progress',params={'student_id':a},headers=hb).status_code == 403
            assert c.get('/api/progress',headers=ha).status_code == 403
            assert c.get('/api/students',headers=ha).status_code == 403
            assert c.post('/api/progress',headers=hb,json={'student_id':a,'task_title':'Wrong account'}).status_code == 403
            created=c.post('/api/progress',headers=ha,json={'student_id':a,'task_title':'Private task','status':'completed','progress_percentage':100})
            assert created.status_code == 201, created.text
            pid=created.json()['id']
            assert c.get(f'/api/progress/{pid}',headers=hb).status_code == 404
            assert c.put(f'/api/progress/{pid}',headers=hb,json={'status':'in_progress'}).status_code == 404
            assert c.delete(f'/api/progress/{pid}',headers=hb).status_code == 404
            assert c.get('/api/progress',params={'student_id':b},headers=hb).json() == []
            assert c.post('/api/mentor/chat',headers=ha,json={'student_id':a,'message':'Explain this','history':[]}).status_code == 200
            assert c.get('/api/mentor/history',params={'student_id':b},headers=hb).json() == []
            assert c.get('/api/mentor/history',params={'student_id':a},headers=hb).status_code == 403
            assert c.post('/api/auth/logout',headers=ha).status_code == 204
            assert c.get('/api/auth/me',headers=ha).status_code == 401
            assert c.post('/api/auth/login',json={'email':'first@example.com','password':'not-the-password'}).status_code == 401
            again=c.post('/api/auth/login',json={'email':'first@example.com','password':'sample-strong-password'})
            assert again.status_code == 200 and again.json()['student']['id'] == a
            ha2={'Authorization':'Bearer '+again.json()['token']}
            assert c.get('/api/progress',params={'student_id':a},headers=ha2).json()[0]['task_title']=='Private task'
            assert len(c.get('/api/mentor/history',params={'student_id':a},headers=ha2).json())==2
            assert c.delete('/api/mentor/history',params={'student_id':a},headers=hb).status_code==403
            assert c.delete('/api/mentor/history',params={'student_id':a},headers=ha2).status_code==204
    finally:
        app.dependency_overrides.clear()
