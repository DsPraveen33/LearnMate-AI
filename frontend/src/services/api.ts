import type { PathwayModule } from '../types';

export interface RoadmapSavePayload {
  student_id: number;
  title: string;
  target_role: string;
  description: string | null;
  status: string | null;
  stages_json: string;
  completion_percentage: number | null;
}

export interface SavedRoadmap extends RoadmapSavePayload {
  id: number;
}

export interface RoadmapDraft {
  save_payload: RoadmapSavePayload;
  milestones: {
    sequence: number;
    title: string;
    description: string;
    estimated_weeks: number;
    skills: string[];
    modules: {
      title: string;
      description: string;
      duration_minutes: number;
      type: PathwayModule['type'];
    }[];
  }[];
}

const SESSION_KEY = 'learnmate.session';
export const getSessionToken = () => sessionStorage.getItem(SESSION_KEY);
export const setSessionToken = (token: string | null) => token ? sessionStorage.setItem(SESSION_KEY, token) : sessionStorage.removeItem(SESSION_KEY);

const API_BASE_URL =
  import.meta.env.VITE_API_URL ||
  (import.meta.env.PROD
    ? 'https://learnmate-ai-95f7.onrender.com'
    : 'http://127.0.0.1:8000');

class ApiError extends Error {
  status: number;
  constructor(message: string, status: number) {
    super(message);
    this.name = 'ApiError';
    this.status = status;
  }
}

async function request<T>(endpoint: string, options: RequestInit = {}): Promise<T> {
  const url = `${API_BASE_URL}${endpoint}`;
  const headers = {
    'Content-Type': 'application/json',
    Accept: 'application/json',
    ...(getSessionToken() ? { Authorization: `Bearer ${getSessionToken()}` } : {}),
    ...options.headers,
  };

  try {
    const res = await fetch(url, { ...options, headers });
    if (!res.ok) {
      let errorDetail = `HTTP ${res.status} ${res.statusText}`;
      try {
        const errorJson = await res.json();
        if (errorJson.detail) {
          errorDetail = typeof errorJson.detail === 'string'
            ? errorJson.detail
            : JSON.stringify(errorJson.detail);
        }
      } catch {
        // Ignored
      }
      throw new ApiError(errorDetail, res.status);
    }
    if (res.status === 204) {
      return null as T;
    }
    return await res.json();
  } catch (err: any) {
    if (err instanceof ApiError) {
      throw err;
    }
    throw new ApiError(
      `Cannot connect to backend server at ${API_BASE_URL}. Ensure FastAPI is running.`,
      0
    );
  }
}

export const api = {
  async register(data: {name: string; email: string; password: string}): Promise<any> {
    return request('/api/auth/register', {method: 'POST', body: JSON.stringify(data)});
  },
  async login(data: {email: string; password: string}): Promise<any> {
    return request('/api/auth/login', {method: 'POST', body: JSON.stringify(data)});
  },
  async me(): Promise<any> { return request('/api/auth/me'); },
  async logout(): Promise<void> { return request('/api/auth/logout', {method: 'POST'}); },
  async getMentorHistory(studentId: number): Promise<any[]> { return request(`/api/mentor/history?student_id=${studentId}`); },
  async clearMentorHistory(studentId: number): Promise<void> { return request(`/api/mentor/history?student_id=${studentId}`, {method: 'DELETE'}); },
  // System Health
  async checkHealth(): Promise<{ status: string; database?: string }> {
    return request('/health');
  },

  // Student Profile
  async getStudent(id: number): Promise<any> {
    return request(`/api/students/${id}`);
  },

  async updateStudent(id: number, data: any): Promise<any> {
    return request(`/api/students/${id}`, {
      method: 'PUT',
      body: JSON.stringify(data),
    });
  },

  // Skills
  async getSkills(category?: string): Promise<any[]> {
    const query = category && category !== 'All' ? `?category=${encodeURIComponent(category)}` : '';
    return request(`/api/skills${query}`);
  },

  // Courses
  async getCourses(category?: string, level?: string): Promise<any[]> {
    const params = new URLSearchParams();
    if (category && category !== 'All') params.append('category', category);
    if (level && level !== 'All') params.append('level', level);
    const all: any[] = [];
    for (let skip = 0; ; skip += 100) {
      params.set('skip', String(skip));
      params.set('limit', '100');
      const page = await request<any[]>(`/api/courses?${params.toString()}`);
      all.push(...page);
      if (page.length < 100) return all;
    }
  },

  async getCourse(id: number): Promise<any> {
    return request(`/api/courses/${id}`);
  },

  async createCourse(data: {
    code: string;
    title: string;
    description: string;
    category: string;
    level?: string;
    duration_hours?: number;
    rating?: number;
    instructor_name?: string;
    syllabus_json?: string;
    is_published?: boolean;
  }): Promise<any> {
    return request('/api/courses', {
      method: 'POST',
      body: JSON.stringify(data),
    });
  },

  async deleteCourse(id: number): Promise<void> {
    return request(`/api/courses/${id}`, {
      method: 'DELETE',
    });
  },

  // Roadmaps
  async getRoadmaps(studentId: number, skip = 0): Promise<SavedRoadmap[]> {
    return request(`/api/roadmaps?student_id=${studentId}&skip=${skip}&limit=100`);
  },

  async generateRoadmap(data: {
    student_id: number;
    learning_goal: string;
    skills: string[];
  }): Promise<RoadmapDraft> {
    return request('/api/roadmaps/generate', {
      method: 'POST',
      body: JSON.stringify(data),
    });
  },

  async saveRoadmap(data: RoadmapSavePayload): Promise<SavedRoadmap> {
    return request('/api/roadmaps', { method: 'POST', body: JSON.stringify(data) });
  },

  async updateRoadmap(id: number, data: any): Promise<any> {
    return request(`/api/roadmaps/${id}`, {
      method: 'PUT',
      body: JSON.stringify(data),
    });
  },

  async sendMentorMessage(data: {
    student_id: number;
    message: string;
    history: { role: 'user' | 'assistant'; content: string }[];
  }): Promise<{ reply: string }> {
    return request('/api/mentor/chat', { method: 'POST', body: JSON.stringify(data) });
  },

  // Assessments
  async getAssessments(studentId: number): Promise<any[]> {
    const all:any[]=[]; for(let skip=0;;skip+=100){const page=await request<any[]>(`/api/assessments?student_id=${studentId}&skip=${skip}&limit=100`);all.push(...page);if(page.length<100)return all;}
  },

  async submitAssessment(data: {
    student_id: number;
    skill_track: string;
    score: number;
    total_questions: number;
    correct_answers: number;
    strengths_json?: string;
    improvements_json?: string;
    answers_json?: string;
  }): Promise<any> {
    return request('/api/assessments', {
      method: 'POST',
      body: JSON.stringify(data),
    });
  },

  // Progress / Tasks
  async getProgress(studentId: number, courseId?: number): Promise<any[]> {
    const query = courseId
      ? `?student_id=${studentId}&course_id=${courseId}`
      : `?student_id=${studentId}`;
    const all:any[]=[];for(let skip=0;;skip+=100){const page=await request<any[]>(`/api/progress${query}&skip=${skip}&limit=100`);all.push(...page);if(page.length<100)return all;}
  },

  async createProgress(data: {
    student_id: number;
    course_id?: number | null;
    task_id?: string;
    task_title: string;
    status: string;
    progress_percentage?: number;
    time_spent_minutes?: number;
  }): Promise<any> {
    return request('/api/progress', {
      method: 'POST',
      body: JSON.stringify(data),
    });
  },

  async updateProgress(id: number, data: any): Promise<any> {
    return request(`/api/progress/${id}`, {
      method: 'PUT',
      body: JSON.stringify(data),
    });
  },

  async deleteProgress(id: number): Promise<void> {
    return request(`/api/progress/${id}`, {
      method: 'DELETE',
    });
  },
};
