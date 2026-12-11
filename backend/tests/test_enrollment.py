from datetime import datetime, timezone

import pytest
from fastapi import HTTPException

from app.models.schemas import CourseCreate, StudentCreate, StudentProgressCreate, StudentProgressUpdate
from app.routers.progress import create_progress, update_progress
from app.services import crud


def test_enrollment_is_idempotent_and_personal(db_session):
    student = crud.create_student(db_session, StudentCreate(name='Learner One', email='learner1@example.com'))
    other = crud.create_student(db_session, StudentCreate(name='Learner Two', email='learner2@example.com'))
    course = crud.create_course(db_session, CourseCreate(code='ENROLL-101', title='Enrollment Test', description='Test course', category='Agentic AI'))
    payload = StudentProgressCreate(student_id=student.id, course_id=course.id, task_id='enrollment', status='completed', progress_percentage=100)
    original = create_progress(payload, db_session)
    assert original.status == 'in_progress'
    assert original.progress_percentage == 0
    assert original.task_title == course.title
    assert create_progress(payload, db_session).id == original.id
    completed = update_progress(original.id, StudentProgressUpdate(status='completed', progress_percentage=100, completed_at=datetime.now(timezone.utc)), db_session)
    assert completed.status == 'completed'
    assert create_progress(payload, db_session).progress_percentage == 100
    withdrawn = update_progress(original.id, StudentProgressUpdate(status='withdrawn'), db_session)
    assert withdrawn.progress_percentage == 100
    restored = update_progress(original.id, StudentProgressUpdate(status='completed'), db_session)
    assert restored.id == original.id and restored.progress_percentage == 100
    second = create_progress(payload.model_copy(update={'student_id': other.id}), db_session)
    assert second.id != original.id and second.progress_percentage == 0
    assert len(crud.get_progress_by_student(db_session, student.id, course.id)) == 1
    assert len(crud.get_progress_by_student(db_session, other.id, course.id)) == 1


def test_enrollment_requires_published_course(db_session):
    student = crud.create_student(db_session, StudentCreate(name='Learner', email='learner@example.com'))
    payload = StudentProgressCreate(student_id=student.id, task_id='enrollment')
    with pytest.raises(HTTPException) as missing:
        create_progress(payload, db_session)
    assert missing.value.status_code == 422
    course = crud.create_course(db_session, CourseCreate(code='PRIVATE-101', title='Private', description='Hidden course', category='Agentic AI', is_published=False))
    with pytest.raises(HTTPException) as unavailable:
        create_progress(payload.model_copy(update={'course_id': course.id}), db_session)
    assert unavailable.value.status_code == 409
