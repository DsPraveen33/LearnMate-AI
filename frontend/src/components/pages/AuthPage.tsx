import { useState } from 'react';
import { BookOpen, ArrowRight, Eye, EyeOff, ShieldCheck } from 'lucide-react';
import { api, setSessionToken } from '../../services/api';

export function AuthPage({onAuthenticated}: {onAuthenticated: (id: number) => void}) {
  const [register, setRegister] = useState(false);
  const [name, setName] = useState('');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [show, setShow] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const submit = async (event: React.FormEvent) => {
    event.preventDefault(); setBusy(true); setError('');
    try {
      const result = register ? await api.register({name, email, password}) : await api.login({email, password});
      setSessionToken(result.token); onAuthenticated(result.student.id);
    } catch (err) { setError(err instanceof Error ? err.message : 'Could not sign in. Please try again.'); }
    finally { setBusy(false); }
  };
  const label = 'block text-sm font-semibold text-slate-700 mb-2';
  const input = 'w-full px-4 py-3.5 rounded-xl border border-slate-200 bg-white focus:outline-none focus:ring-2 focus:ring-indigo-500 text-slate-900';
  return <main className="min-h-screen grid lg:grid-cols-[1.1fr_1fr] bg-slate-50">
    <section className="bg-[#172554] text-white flex flex-col justify-between p-8 sm:p-14 lg:p-20">
      <div className="flex gap-3 items-center text-lg font-bold"><BookOpen className="w-7 h-7"/> LearnMate AI</div>
      <div className="max-w-lg my-14"><p className="text-blue-200 font-medium mb-5">Your learning, on your terms.</p><h1 className="text-4xl lg:text-6xl leading-tight font-bold tracking-tight">Make progress that belongs to you.</h1><p className="mt-6 text-blue-100/80 text-lg leading-relaxed">Build your own learning plan, keep track of your skills, and get help from your AI study mentor whenever you need it.</p></div>
      <div className="flex gap-2 text-sm text-blue-100/80"><ShieldCheck className="w-5 h-5"/> Your account keeps your learning history separate.</div>
    </section>
    <section className="flex items-center justify-center p-7 sm:p-12"><div className="max-w-sm w-full">
      <p className="text-indigo-600 text-sm font-bold mb-2">Student workspace</p>
      <h2 className="text-3xl font-bold tracking-tight text-slate-900">{register ? 'Create your account' : 'Welcome back'}</h2>
      <p className="mt-2 mb-8 text-slate-500">{register ? 'Start a personal learning journey.' : 'Sign in to pick up where you left off.'}</p>
      <form onSubmit={submit} className="space-y-5">
        {register && <div><label className={label} htmlFor="name">Full name</label><input className={input} id="name" value={name} onChange={e=>setName(e.target.value)} required maxLength={100} autoComplete="name"/></div>}
        <div><label className={label} htmlFor="email">Email address</label><input className={input} id="email" type="email" value={email} onChange={e=>setEmail(e.target.value)} required autoComplete="email"/></div>
        <div><label className={label} htmlFor="password">Password</label><div className="relative"><input className={input+' pr-12'} id="password" type={show?'text':'password'} value={password} onChange={e=>setPassword(e.target.value)} required minLength={register?8:1} maxLength={128} autoComplete={register?'new-password':'current-password'}/><button type="button" aria-label={show?'Hide password':'Show password'} className="absolute right-4 top-4 text-slate-500" onClick={()=>setShow(!show)}>{show?<EyeOff size={20}/>:<Eye size={20}/>}</button></div>{register && <p className="text-xs text-slate-500 mt-2">Use at least 8 characters.</p>}</div>
        {error && <p role="alert" className="text-sm text-red-700 bg-red-50 p-3 rounded-lg">{error}</p>}
        <button disabled={busy} type="submit" className="w-full rounded-xl bg-indigo-600 hover:bg-indigo-700 text-white py-3.5 font-semibold flex items-center justify-center gap-2 disabled:opacity-60">{busy?'Please wait…':register?'Create account':'Sign in'}<ArrowRight size={18}/></button>
      </form>
      <p className="text-sm text-slate-500 text-center mt-7">{register?'Already have an account?':'New to LearnMate?'} <button onClick={()=>{setRegister(!register);setError('');setPassword('');}} className="text-indigo-600 font-bold">{register?'Sign in':'Create account'}</button></p>
    </div></section>
  </main>;
}
