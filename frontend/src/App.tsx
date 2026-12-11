import React, { useState, useEffect, useCallback, useRef } from 'react';
import { Layout } from './components/layout/Layout';
import { DashboardPage } from './components/pages/DashboardPage';
import { LearningPathPage } from './components/pages/LearningPathPage';
import { SkillAssessmentPage } from './components/pages/SkillAssessmentPage';
import { CourseExplorerPage } from './components/pages/CourseExplorerPage';
import { AIMentorPage } from './components/pages/AIMentorPage';
import { ProgressTrackerPage } from './components/pages/ProgressTrackerPage';
import { ProfilePage } from './components/pages/ProfilePage';
import { api, type SavedRoadmap } from './services/api';
import { sampleAssessmentQuestions } from './data/mockData';
import { AuthPage } from './components/pages/AuthPage';
import { getSessionToken, setSessionToken } from './services/api';
import {
  NavigationTab,
  StudentProfile,
  LearningTask,
  Course,
  SkillItem,
  LearningPathway,
  PathwayModule,
  PathwayStage,
  NotificationItem,
} from './types';
import { Sparkles, X, AlertTriangle, LogOut } from 'lucide-react';

function toLearningPathway(saved: SavedRoadmap): LearningPathway {
  const stages: PathwayStage[] = JSON.parse(saved.stages_json);
  if (!Array.isArray(stages) || !stages.every(stage => Array.isArray(stage?.modules))) {
    throw new Error('The saved roadmap has invalid stages.');
  }
  const modules = stages.flatMap(stage => stage.modules);
  const minutes = modules.reduce((total, module) => {
    const hours = Number(module.duration.match(/(\d+(?:\.\d+)?)\s*(?:hr|hour)/i)?.[1] ?? 0);
    const mins = Number(module.duration.match(/(\d+)\s*min/i)?.[1] ?? 0);
    return total + hours * 60 + mins;
  }, 0);
  return {
    id: saved.id,
    dbId: saved.id,
    title: saved.title,
    subtitle: `Target Role: ${saved.target_role}`,
    description: saved.description ?? '',
    totalStages: stages.length,
    totalModules: modules.length,
    completedModules: modules.filter(module => module.completed).length,
    estimatedTotalHours: Math.round(minutes / 6) / 10,
    stages,
  };
}

const emptyPathway: LearningPathway = {id: 'none', title: 'Your learning path', subtitle: 'Create a roadmap to begin', description: 'Generate a personalized roadmap based on your goal and current skills.', totalStages: 0, totalModules: 0, completedModules: 0, estimatedTotalHours: 0, stages: []};
const defaultAvatar = 'data:image/svg+xml,%3Csvg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64"%3E%3Crect width="64" height="64" rx="16" fill="%23e0e7ff"/%3E%3Ccircle cx="32" cy="24" r="11" fill="%234f46e5"/%3E%3Cpath d="M13 58c0-16 38-16 38 0" fill="%234f46e5"/%3E%3C/svg%3E';
const emptyStudent = (id:number): StudentProfile => ({id,name:'',email:'',title:'Student',track:'',avatar:defaultAvatar,currentStreak:0,longestStreak:0,streakFrozen:false,totalHours:0,completedCourses:0,skillsMastered:0,pathwayCompletion:0,level:1,xpPoints:0,xpToNextLevel:500,dailyGoalMinutes:45,weeklyGoalHours:5,preferredLearningStyle:'Hands-on Labs',careerGoal:''});
const emptyWeek = () => Array.from({length:7},(_,i)=>{const date=new Date();date.setDate(date.getDate()-6+i);return {day:date.toLocaleDateString('en-US',{weekday:'short'}),date:date.toDateString(),hours:0,completedModules:0};});

export function App() {
  const [id,setId] = useState<number|null>(null);
  const [checking,setChecking] = useState(Boolean(getSessionToken()));
  useEffect(()=>{ if (getSessionToken()) api.me().then(s=>setId(s.id)).catch(()=>setSessionToken(null)).finally(()=>setChecking(false)); },[]);
  const logout=async()=>{try{await api.logout();}catch{}finally{setSessionToken(null);setId(null);}};
  if (checking) return <div className="min-h-screen grid place-items-center text-slate-600">Restoring your account…</div>;
  if (id===null) return <AuthPage onAuthenticated={setId}/>;
  return <StudentWorkspace key={id} studentId={id} onLogout={logout}/>;
}

function StudentWorkspace({studentId,onLogout}:{studentId:number;onLogout:()=>void}) {
  const [activeTab,setActiveTab]=useState<NavigationTab>('dashboard');
  const [student,setStudent]=useState<StudentProfile>(()=>emptyStudent(studentId));
  const [tasks,setTasks]=useState<LearningTask[]>([]);
  const [courses,setCourses]=useState<Course[]>([]);
  const [skills,setSkills]=useState<SkillItem[]>([]);
  const [pathway,setPathway]=useState<LearningPathway>(emptyPathway);
  const [progress,setProgress]=useState<any[]>([]);
  const [assessments,setAssessments]=useState<any[]>([]);
  const [weeklyActivity,setWeeklyActivity]=useState(emptyWeek);
  const [notifications,setNotifications]=useState<NotificationItem[]>([]);
  const [toastMessage,setToastMessage]=useState<string|null>(null);
  const [loading,setLoading]=useState(true);
  const courseActions = useRef(new Set<number>());
  const [error,setError]=useState<string|null>(null);
  const showToast=(message:string)=>{ setToastMessage(message);setTimeout(()=>setToastMessage(prev=>prev===message?null:prev),4000); };
  const loadBackendData=useCallback(async()=>{
    setError(null);
    try {
      const [s,dbCourses,dbSkills,dbProgress,dbAssessments] = await Promise.all([api.getStudent(studentId),api.getCourses(),api.getSkills(),api.getProgress(studentId),api.getAssessments(studentId)]);
      setProgress(dbProgress);setAssessments(dbAssessments);
      const roadmapPages:SavedRoadmap[]=[]; for(let skip=0;;skip+=100){const page=await api.getRoadmaps(studentId,skip);roadmapPages.push(...page);if(page.length<100)break;}
      const latest=roadmapPages.sort((a,b)=>b.id-a.id)[0];
      const saved=latest?toLearningPathway(latest):emptyPathway;setPathway(saved);
      const personalTasks=dbProgress.filter(p=>p.task_id!=='enrollment');
      const completed=personalTasks.filter(p=>p.status==='completed');
      const xp=completed.length*50+dbAssessments.reduce((sum,a)=>sum+Math.round(a.score*3),0);
      const assessedTracks=new Set(dbAssessments.filter(a=>a.score>=80).map(a=>a.skill_track));
      const week=emptyWeek(); for(const item of completed){const date=new Date(item.completed_at||item.created_at);const day=week.find(x=>x.date===date.toDateString()); if(day){day.hours+=Number(item.time_spent_minutes||0)/60;day.completedModules++;}}
      setWeeklyActivity(week.map(x=>({...x,hours:Math.round(x.hours*100)/100})));
      const activityDays=new Set(completed.map(p=>new Date(p.completed_at||p.created_at).toDateString()));
      let streak=0;const day=new Date();if(!activityDays.has(day.toDateString()))day.setDate(day.getDate()-1);while(activityDays.has(day.toDateString())){streak++;day.setDate(day.getDate()-1);}
      setStudent({...emptyStudent(studentId),name:s.name,email:s.email,title:s.title||'Student',track:s.track||'',careerGoal:s.career_goal||'',preferredLearningStyle:s.preferred_learning_style||'Hands-on Labs',dailyGoalMinutes:s.daily_goal_minutes||45,weeklyGoalHours:Math.round((s.daily_goal_minutes||45)*7/60*10)/10,totalHours:Math.round(completed.reduce((sum,p)=>sum+Number(p.time_spent_minutes||0),0)/60*100)/100,completedCourses:new Set(dbProgress.filter(p=>p.task_id==='enrollment'&&p.status==='completed'&&p.course_id!=null).map(p=>p.course_id)).size,skillsMastered:assessedTracks.size,level:1+Math.floor(xp/500),xpPoints:xp,xpToNextLevel:(1+Math.floor(xp/500))*500,pathwayCompletion:saved.totalModules?Math.round(saved.completedModules/saved.totalModules*100):0,currentStreak:streak,longestStreak:streak,todayMinutes:Math.round(week[6].hours*60)});
      const gradients=['from-blue-600 to-indigo-700','from-indigo-600 to-violet-700','from-cyan-600 to-blue-700'];
      setCourses(dbCourses.map((c:any,i:number)=>{let syllabus=[];try{const parsed=JSON.parse(c.syllabus_json||'[]');if(Array.isArray(parsed))syllabus=parsed;}catch{} const enrolled=dbProgress.find(p=>p.task_id==='enrollment'&&p.course_id===c.id&&p.status!=='withdrawn');return {id:c.id,code:c.code,title:c.title,description:c.description,category:c.category,instructor:{name:c.instructor_name||'LearnMate',role:'Course educator',avatar:defaultAvatar},level:c.level||'Intermediate',durationHours:c.duration_hours||0,modulesCount:syllabus.length,rating:c.rating||0,reviewCount:0,enrolledStudents:0,progressPercentage:enrolled?.progress_percentage,isEnrolled:Boolean(enrolled),isFeatured:false,tags:[c.category,c.level],gradient:gradients[i%3],syllabus};}));
      setSkills(dbSkills.map(s=>{const score=Math.max(0,...dbAssessments.filter(a=>a.skill_track===s.name).map(a=>a.score));return {id:s.id,name:s.name,category:s.category,level:score>=80?'Advanced':score>=50?'Intermediate':'Beginner',percentage:score,modulesCount:0,recentGain:0};}));
      setTasks(personalTasks.map(p=>({id:`task-${p.id}`,dbId:p.id,title:p.task_title||'Learning task',course:p.course_id?dbCourses.find(c=>c.id===p.course_id)?.title||'Course':'Independent study',dueDate:p.status==='completed'?'Completed':'In progress',durationMinutes:p.time_spent_minutes||0,completed:p.status==='completed',priority:'medium',category:'coding'})));
    } catch(e:any){setError(e.message||'Could not load your learning data.');} finally{setLoading(false);}
  },[studentId]);
  useEffect(()=>{loadBackendData();},[loadBackendData]);
  const action=async(fn:()=>Promise<void>)=>{try{await fn();await loadBackendData();}catch(e:any){showToast(e.message||'Could not save your change.');}};
  const handleToggleTask=(id:string)=>action(async()=>{const task=tasks.find(t=>t.id===id);if(!task?.dbId)return;await api.updateProgress(task.dbId,{status:task.completed?'in_progress':'completed',progress_percentage:task.completed?0:100,completed_at:task.completed?null:new Date().toISOString()});showToast('Task progress saved.');});
  const handleAddTask=(title:string,_course:string,durationMinutes:number)=>action(async()=>{await api.createProgress({student_id:studentId,course_id:Number(courses.find(c=>c.title===_course)?.id)||null,task_title:title,status:'in_progress',progress_percentage:0,time_spent_minutes:durationMinutes});showToast('Task saved.');});
  const courseAction=async(id:string|number,fn:()=>Promise<void>)=>{
    const key=Number(id);
    if(courseActions.current.has(key))return;
    courseActions.current.add(key);
    try{await action(fn);}finally{courseActions.current.delete(key);}
  };
  const handleToggleEnroll=(id:string|number)=>courseAction(id,async()=>{const course=courses.find(c=>c.id===id);if(!course)return;const enrolled=progress.find(p=>p.task_id==='enrollment'&&p.course_id===Number(id));if(enrolled){const active=enrolled.status!=='withdrawn';if(active&&!window.confirm('Withdraw from this course? Your saved record will remain.'))return;await api.updateProgress(enrolled.id,{status:active?'withdrawn':enrolled.progress_percentage===100?'completed':'in_progress'});}else await api.createProgress({student_id:studentId,course_id:Number(id),task_id:'enrollment',task_title:course.title,status:'in_progress',progress_percentage:0,time_spent_minutes:0});showToast(enrolled&&enrolled.status!=='withdrawn'?'Enrollment withdrawn.':'Enrollment saved.');});
  const handleCompleteCourse=(id:string|number)=>courseAction(id,async()=>{const enrolled=progress.find(p=>p.task_id==='enrollment'&&p.course_id===Number(id)&&p.status!=='withdrawn');if(!enrolled||enrolled.status==='completed')return;await api.updateProgress(enrolled.id,{status:'completed',progress_percentage:100,completed_at:new Date().toISOString()});showToast('Course completion saved.');});
  const handleCompleteAssessment=(score:number,answers:Record<string,number>)=>action(async()=>{const results=sampleAssessmentQuestions.map(q=>({id:q.id,skill:q.skill,answer:answers[q.id]??null,correct:answers[q.id]===q.correctAnswer}));await api.submitAssessment({student_id:studentId,skill_track:'Agentic AI Systems Architect',score,total_questions:sampleAssessmentQuestions.length,correct_answers:results.filter(q=>q.correct).length,answers_json:JSON.stringify(results),strengths_json:JSON.stringify(results.filter(q=>q.correct).map(q=>q.skill)),improvements_json:JSON.stringify(results.filter(q=>!q.correct).map(q=>q.skill))});showToast(`Assessment saved: ${score}%.`);});
  const moduleKey=(m:PathwayModule)=>`module:${pathway.dbId}:${m.id}`;
  const handleLaunchModule=(m:PathwayModule)=>action(async()=>{if(!pathway.dbId||m.completed)return;sessionStorage.setItem(`learnmate.start.${studentId}.${moduleKey(m)}`,String(Date.now()));if(!progress.some(p=>p.task_id===moduleKey(m)))await api.createProgress({student_id:studentId,task_id:moduleKey(m),task_title:m.title,status:'in_progress',progress_percentage:0,time_spent_minutes:0});showToast('Module started. Mark it complete when you finish.');});
  const handleCompleteModule=(m:PathwayModule)=>action(async()=>{if(!pathway.dbId)return;let unlocked=false;const updated=pathway.stages.map(stage=>{const modules=stage.modules.map(x=>({...x,completed:x.id===m.id?true:x.completed}));const complete=modules.filter(x=>x.completed).length;const status=complete===modules.length?'completed':!unlocked?'in_progress':'locked';if(status==='in_progress')unlocked=true;return {...stage,status,completionPercentage:modules.length?Math.round(100*complete/modules.length):0,modules:modules.map(x=>({...x,locked:status==='locked'&&!x.completed,inProgress:status==='in_progress'&&!x.completed}))};});const all=updated.flatMap(s=>s.modules);await api.updateRoadmap(pathway.dbId,{stages_json:JSON.stringify(updated),completion_percentage:all.length?100*all.filter(x=>x.completed).length/all.length:0});const record=progress.find(p=>p.task_id===moduleKey(m));const started=Number(sessionStorage.getItem(`learnmate.start.${studentId}.${moduleKey(m)}`)||Date.now());const minutes=Math.max(0, Math.round((Date.now()-started)/60000));if(record)await api.updateProgress(record.id,{status:'completed',progress_percentage:100,time_spent_minutes:minutes,completed_at:new Date().toISOString()});else await api.createProgress({student_id:studentId,task_id:moduleKey(m),task_title:m.title,status:'completed',progress_percentage:100,time_spent_minutes:minutes});showToast('Module completed and saved.');});
  const handleUpdateProfile=(updated:Partial<StudentProfile>)=>action(async()=>{await api.updateStudent(studentId,{name:updated.name,email:updated.email,career_goal:updated.careerGoal,daily_goal_minutes:updated.dailyGoalMinutes,preferred_learning_style:updated.preferredLearningStyle});showToast('Profile saved.');});
  if(loading)return <div className="min-h-screen grid place-items-center text-slate-600">Loading your learning workspace…</div>;
  if(!student.name)return <div className="min-h-screen grid place-items-center"><div className="text-center"><p className="text-red-700">{error||'Could not load your account.'}</p><button onClick={onLogout} className="mt-4 text-indigo-600 font-bold">Sign in again</button></div></div>;
  return <Layout activeTab={activeTab} onTabChange={setActiveTab} student={student} savedPathway={pathway.dbId==null?null:pathway} notifications={notifications} onMarkAllNotificationsRead={()=>setNotifications(prev=>prev.map(n=>({...n,read:true})))}>
    <div className="mb-6 flex flex-wrap items-center justify-between gap-3 px-4 py-2.5 rounded-xl bg-white border border-slate-200 text-xs"><span className={error?'text-red-700':'text-emerald-700'}>{error?<><AlertTriangle className="inline w-4 h-4"/> {error}</>:<>● Your data is saved in your personal workspace</>}</span><div className="flex gap-4 items-center"><button onClick={loadBackendData} className="font-semibold text-indigo-600">Refresh</button><button onClick={onLogout} className="flex gap-1 items-center font-semibold text-slate-600"><LogOut size={15}/> Sign out</button></div></div>
    {toastMessage&&<div role="status" className="fixed bottom-6 right-6 z-50 bg-slate-900 text-white text-sm px-4 py-3 rounded-xl shadow-lg flex items-center gap-3"><Sparkles size={16}/>{toastMessage}<button onClick={()=>setToastMessage(null)}><X size={16}/></button></div>}
    {activeTab==='dashboard'&&<DashboardPage pathway={pathway} student={student} skills={skills} tasks={tasks} courses={courses} weeklyActivity={weeklyActivity} onNavigateTab={setActiveTab} onToggleTask={handleToggleTask} onAddTask={handleAddTask} onToggleEnroll={handleToggleEnroll} onCompleteCourse={handleCompleteCourse}/>}
    {activeTab==='pathway'&&<LearningPathPage pathway={pathway} studentId={studentId} onRoadmapSaved={saved=>{setPathway(toLearningPathway(saved));loadBackendData();}} onLaunchModule={handleLaunchModule} onCompleteModule={handleCompleteModule}/>}
    {activeTab==='assessment'&&<SkillAssessmentPage questions={sampleAssessmentQuestions} skills={skills} onCompleteAssessment={handleCompleteAssessment}/>}
    {activeTab==='courses'&&<CourseExplorerPage courses={courses} onToggleEnroll={handleToggleEnroll} onCompleteCourse={handleCompleteCourse}/>}
    <div hidden={activeTab!=='mentor'}><AIMentorPage key={studentId} active={activeTab==='mentor'} studentId={studentId} pathwayTitle={pathway.dbId==null?undefined:pathway.title}/></div>
    {activeTab==='progress'&&<ProgressTrackerPage student={student} skills={skills} weeklyActivity={weeklyActivity} tasks={tasks} assessments={assessments} onTriggerToast={showToast}/>}
    {activeTab==='profile'&&<ProfilePage student={student} badges={[]} onUpdateProfile={handleUpdateProfile} onTriggerToast={showToast}/>}
  </Layout>;
}
export default App;
