from typing import Optional, List
from datetime import datetime, timezone
from sqlalchemy.orm import Session
from app.database.records import list_records, first_record
from app.models.db_models import (
    Student,
    Skill,
    Course,
    LearningRoadmap,
    AssessmentResult,
    StudentProgress,
)
from app.models.schemas import (
    StudentCreate,
    StudentUpdate,
    SkillCreate,
    SkillUpdate,
    CourseCreate,
    CourseUpdate,
    LearningRoadmapCreate,
    LearningRoadmapUpdate,
    AssessmentResultCreate,
    StudentProgressCreate,
    StudentProgressUpdate,
)


def utc_now():
    return datetime.now(timezone.utc)


# ==========================================
# Student CRUD
# ==========================================

def get_student(db: Session, student_id: int) -> Optional[Student]:
    return db.get(Student, student_id)


def get_student_by_email(db: Session, email: str) -> Optional[Student]:
    return first_record(db, Student, {'email': email}, case_insensitive=('email',))


def get_students(db: Session, skip: int = 0, limit: int = 100) -> List[Student]:
    return list_records(db, Student, skip=skip, limit=limit)


def create_student(db: Session, student_in: StudentCreate) -> Student:
    student = Student(**student_in.model_dump())
    db.add(student)
    db.commit()
    db.refresh(student)
    return student


def update_student(db: Session, student_id: int, student_in: StudentUpdate) -> Optional[Student]:
    student = get_student(db, student_id)
    if not student:
        return None
    update_data = student_in.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(student, field, value)
    student.updated_at = utc_now()
    db.commit()
    db.refresh(student)
    return student


def delete_student(db: Session, student_id: int) -> bool:
    student = get_student(db, student_id)
    if not student:
        return False
    db.delete(student)
    db.commit()
    return True


# ==========================================
# Skill CRUD
# ==========================================

def get_skill(db: Session, skill_id: int) -> Optional[Skill]:
    return db.get(Skill, skill_id)


def get_skill_by_name(db: Session, name: str) -> Optional[Skill]:
    return first_record(db, Skill, {'name': name})


def get_skills(db: Session, category: Optional[str] = None, skip: int = 0, limit: int = 100) -> List[Skill]:
    return list_records(db, Skill, {'category': category} if category else {}, skip=skip, limit=limit)


def create_skill(db: Session, skill_in: SkillCreate) -> Skill:
    skill = Skill(**skill_in.model_dump())
    db.add(skill)
    db.commit()
    db.refresh(skill)
    return skill


def update_skill(db: Session, skill_id: int, skill_in: SkillUpdate) -> Optional[Skill]:
    skill = get_skill(db, skill_id)
    if not skill:
        return None
    update_data = skill_in.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(skill, field, value)
    db.commit()
    db.refresh(skill)
    return skill


def delete_skill(db: Session, skill_id: int) -> bool:
    skill = get_skill(db, skill_id)
    if not skill:
        return False
    db.delete(skill)
    db.commit()
    return True


# ==========================================
# Course CRUD
# ==========================================

def get_course(db: Session, course_id: int) -> Optional[Course]:
    return db.get(Course, course_id)


def get_course_by_code(db: Session, code: str) -> Optional[Course]:
    return first_record(db, Course, {'code': code})


def get_courses(
    db: Session,
    category: Optional[str] = None,
    level: Optional[str] = None,
    skip: int = 0,
    limit: int = 100,
) -> List[Course]:
    filters = {}
    if category: filters['category'] = category
    if level: filters['level'] = level
    return list_records(db, Course, filters, sort='id', skip=skip, limit=limit)


def create_course(db: Session, course_in: CourseCreate) -> Course:
    course = Course(**course_in.model_dump())
    db.add(course)
    db.commit()
    db.refresh(course)
    return course


def update_course(db: Session, course_id: int, course_in: CourseUpdate) -> Optional[Course]:
    course = get_course(db, course_id)
    if not course:
        return None
    update_data = course_in.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(course, field, value)
    db.commit()
    db.refresh(course)
    return course


def delete_course(db: Session, course_id: int) -> bool:
    course = get_course(db, course_id)
    if not course:
        return False
    db.delete(course)
    db.commit()
    return True


# ==========================================
# Learning Roadmap CRUD
# ==========================================

def get_roadmap(db: Session, roadmap_id: int) -> Optional[LearningRoadmap]:
    return db.get(LearningRoadmap, roadmap_id)


def get_roadmaps_by_student(
    db: Session, student_id: int, skip: int = 0, limit: int = 100
) -> List[LearningRoadmap]:
    return list_records(db, LearningRoadmap, {'student_id': student_id}, skip=skip, limit=limit)


def create_roadmap(db: Session, roadmap_in: LearningRoadmapCreate) -> LearningRoadmap:
    roadmap = LearningRoadmap(**roadmap_in.model_dump())
    db.add(roadmap)
    db.commit()
    db.refresh(roadmap)
    return roadmap


def update_roadmap(
    db: Session, roadmap_id: int, roadmap_in: LearningRoadmapUpdate
) -> Optional[LearningRoadmap]:
    roadmap = get_roadmap(db, roadmap_id)
    if not roadmap:
        return None
    update_data = roadmap_in.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(roadmap, field, value)
    roadmap.updated_at = utc_now()
    db.commit()
    db.refresh(roadmap)
    return roadmap


def delete_roadmap(db: Session, roadmap_id: int) -> bool:
    roadmap = get_roadmap(db, roadmap_id)
    if not roadmap:
        return False
    db.delete(roadmap)
    db.commit()
    return True


# ==========================================
# Assessment Result CRUD
# ==========================================

def get_assessment(db: Session, assessment_id: int) -> Optional[AssessmentResult]:
    return db.get(AssessmentResult, assessment_id)


def get_assessments_by_student(
    db: Session, student_id: int, skip: int = 0, limit: int = 100
) -> List[AssessmentResult]:
    return list_records(db, AssessmentResult, {'student_id': student_id}, sort='taken_at', descending=True, skip=skip, limit=limit)


def create_assessment(
    db: Session, assessment_in: AssessmentResultCreate
) -> AssessmentResult:
    assessment = AssessmentResult(**assessment_in.model_dump())
    db.add(assessment)
    db.commit()
    db.refresh(assessment)
    return assessment


# ==========================================
# Student Progress CRUD
# ==========================================

def get_progress(db: Session, progress_id: int) -> Optional[StudentProgress]:
    return db.get(StudentProgress, progress_id)


def get_progress_by_student(
    db: Session,
    student_id: int,
    course_id: Optional[int] = None,
    skip: int = 0,
    limit: int = 100,
) -> List[StudentProgress]:
    filters = {'student_id': student_id}
    if course_id: filters['course_id'] = course_id
    return list_records(db, StudentProgress, filters, sort='id', skip=skip, limit=limit)


def get_course_enrollment(db: Session, student_id: int, course_id: int) -> Optional[StudentProgress]:
    return first_record(db, StudentProgress, {'student_id': student_id, 'course_id': course_id, 'task_id': 'enrollment'}, sort='id')


def create_progress(
    db: Session, progress_in: StudentProgressCreate
) -> StudentProgress:
    progress = StudentProgress(**progress_in.model_dump())
    db.add(progress)
    db.commit()
    db.refresh(progress)
    return progress


def update_progress(
    db: Session, progress_id: int, progress_in: StudentProgressUpdate
) -> Optional[StudentProgress]:
    progress = get_progress(db, progress_id)
    if not progress:
        return None
    update_data = progress_in.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(progress, field, value)
    db.commit()
    db.refresh(progress)
    return progress


def delete_progress(db: Session, progress_id: int) -> bool:
    progress = get_progress(db, progress_id)
    if not progress:
        return False
    db.delete(progress)
    db.commit()
    return True
