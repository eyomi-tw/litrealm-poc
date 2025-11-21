import axios from 'axios';
import type {
  LoginRequest,
  RegisterRequest,
  AuthResponse,
  User,
  Project,
  ProjectCreate,
  ProjectUpdate,
  Chapter,
  ChapterCreate,
  ChapterUpdate,
  ChapterSnapshot,
  Character,
  CharacterCreate,
  CharacterUpdate,
  Quest,
  QuestCreate,
  QuestUpdate,
  WorldState,
  WorldStateCreate,
  Outline,
  OutlineCreate,
  OutlineUpdate,
  WorldStateUpdate,
} from '../types';

const API_BASE_URL = 'http://localhost:8000/api';

// Create axios instance
const api = axios.create({
  baseURL: API_BASE_URL,
});

// Add auth token to requests
api.interceptors.request.use((config) => {
  const token = localStorage.getItem('access_token');
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

// Auth API
export const authApi = {
  login: async (credentials: LoginRequest): Promise<AuthResponse> => {
    const formData = new FormData();
    formData.append('username', credentials.username);
    formData.append('password', credentials.password);
    const response = await axios.post(`${API_BASE_URL}/auth/login`, formData);
    return response.data;
  },

  register: async (data: RegisterRequest): Promise<User> => {
    const response = await axios.post(`${API_BASE_URL}/auth/register`, data);
    return response.data;
  },

  getCurrentUser: async (): Promise<User> => {
    const response = await api.get('/auth/me');
    return response.data;
  },
};

// Projects API
export const projectsApi = {
  list: async (): Promise<Project[]> => {
    const response = await api.get('/projects');
    return response.data;
  },

  get: async (id: string): Promise<Project> => {
    const response = await api.get(`/projects/${id}`);
    return response.data;
  },

  create: async (data: ProjectCreate): Promise<Project> => {
    const response = await api.post('/projects', data);
    return response.data;
  },

  update: async (id: string, data: ProjectUpdate): Promise<Project> => {
    const response = await api.put(`/projects/${id}`, data);
    return response.data;
  },

  delete: async (id: string): Promise<void> => {
    await api.delete(`/projects/${id}`);
  },
};

// Chapters API
export const chaptersApi = {
  listByProject: async (projectId: string): Promise<Chapter[]> => {
    const response = await api.get(`/chapters/project/${projectId}`);
    return response.data;
  },

  get: async (id: string): Promise<Chapter> => {
    const response = await api.get(`/chapters/${id}`);
    return response.data;
  },

  create: async (data: ChapterCreate): Promise<Chapter> => {
    const response = await api.post('/chapters', data);
    return response.data;
  },

  update: async (id: string, data: ChapterUpdate): Promise<Chapter & { validation?: any }> => {
    const response = await api.put(`/chapters/${id}`, data);
    return response.data;
  },

  delete: async (id: string): Promise<void> => {
    await api.delete(`/chapters/${id}`);
  },

  deleteAllByProject: async (projectId: string): Promise<{ message: string; deleted_count: number }> => {
    const response = await api.delete(`/chapters/project/${projectId}/all`);
    return response.data;
  },

  generateContent: async (chapterId: string, projectId: string, targetWordCount: number = 2500): Promise<Chapter> => {
    const response = await api.post(`/chapters/${chapterId}/generate-content`, null, {
      params: { project_id: projectId, target_word_count: targetWordCount },
    });
    return response.data;
  },

  getSnapshots: async (chapterId: string): Promise<ChapterSnapshot[]> => {
    const response = await api.get(`/chapters/${chapterId}/snapshots`);
    return response.data;
  },

  completeChapter: async (chapterId: string): Promise<{ message: string; snapshot_id: string; snapshot_type: string; characters_captured: number; quests_captured: number; characters_updated?: number; quests_updated?: number }> => {
    const response = await api.post(`/chapters/${chapterId}/complete`);
    return response.data;
  },

  verifyChapter: async (chapterId: string, targetWordCount?: number): Promise<any> => {
    const params = targetWordCount ? { target_word_count: targetWordCount } : {};
    const response = await api.post(`/chapters/${chapterId}/verify`, null, { params });
    return response.data;
  },

  generateAllEmptyChapters: async (
    projectId: string,
    minTotalWords: number = 40000,
    targetWordCountPerChapter?: number
  ): Promise<{
    message: string;
    chapters_processed: number;
    chapters_failed: number;
    total_chapters: number;
    results: Array<{
      chapter_id: string;
      chapter_title: string;
      status: string;
      word_count?: number;
      error?: string;
    }>;
  }> => {
    const params = new URLSearchParams({ min_total_words: minTotalWords.toString() });
    if (targetWordCountPerChapter) {
      params.append('target_word_count_per_chapter', targetWordCountPerChapter.toString());
    }
    const response = await api.post(`/chapters/project/${projectId}/generate-all-empty?${params.toString()}`);
    return response.data;
  },
};

// Characters API
export const charactersApi = {
  listByProject: async (projectId: string): Promise<Character[]> => {
    const response = await api.get(`/characters/project/${projectId}`);
    return response.data;
  },

  get: async (id: string): Promise<Character> => {
    const response = await api.get(`/characters/${id}`);
    return response.data;
  },

  create: async (data: CharacterCreate): Promise<Character> => {
    const response = await api.post('/characters', data);
    return response.data;
  },

  update: async (id: string, data: CharacterUpdate): Promise<Character> => {
    const response = await api.put(`/characters/${id}`, data);
    return response.data;
  },

  delete: async (id: string): Promise<void> => {
    await api.delete(`/characters/${id}`);
  },
};

// Quests API
export const questsApi = {
  listByProject: async (projectId: string): Promise<Quest[]> => {
    const response = await api.get(`/quests/project/${projectId}`);
    return response.data;
  },

  get: async (id: string): Promise<Quest> => {
    const response = await api.get(`/quests/${id}`);
    return response.data;
  },

  create: async (data: QuestCreate): Promise<Quest> => {
    const response = await api.post('/quests', data);
    return response.data;
  },

  update: async (id: string, data: QuestUpdate): Promise<Quest> => {
    const response = await api.put(`/quests/${id}`, data);
    return response.data;
  },

  delete: async (id: string): Promise<void> => {
    await api.delete(`/quests/${id}`);
  },
};

// World States API
export const worldStatesApi = {
  listByProject: async (projectId: string): Promise<WorldState[]> => {
    const response = await api.get(`/world-states/project/${projectId}`);
    return response.data;
  },

  get: async (id: string): Promise<WorldState> => {
    const response = await api.get(`/world-states/${id}`);
    return response.data;
  },

  create: async (data: WorldStateCreate): Promise<WorldState> => {
    const response = await api.post('/world-states', data);
    return response.data;
  },

  update: async (id: string, data: WorldStateUpdate): Promise<WorldState> => {
    const response = await api.put(`/world-states/${id}`, data);
    return response.data;
  },

  delete: async (id: string): Promise<void> => {
    await api.delete(`/world-states/${id}`);
  },
};

// Outlines API
export const outlinesApi = {
  list: async (projectId: string): Promise<Outline[]> => {
    const response = await api.get('/outlines', {
      params: { project_id: projectId },
    });
    return response.data;
  },

  get: async (id: string): Promise<Outline> => {
    const response = await api.get(`/outlines/${id}`);
    return response.data;
  },

  create: async (data: OutlineCreate): Promise<Outline> => {
    const response = await api.post('/outlines', data);
    return response.data;
  },

  update: async (id: string, data: OutlineUpdate): Promise<Outline> => {
    const response = await api.put(`/outlines/${id}`, data);
    return response.data;
  },

  delete: async (id: string): Promise<void> => {
    await api.delete(`/outlines/${id}`);
  },

  generateWithAI: async (projectId: string, prompt: string, numChapters: number = 10): Promise<Outline> => {
    const response = await api.post('/outlines/generate-ai', null, {
      params: { project_id: projectId, prompt, num_chapters: numChapters },
    });
    return response.data;
  },

  generateChapters: async (outlineId: string): Promise<{ message: string; chapters_created: number; chapter_ids: string[] }> => {
    const response = await api.post(`/outlines/${outlineId}/generate-chapters`);
    return response.data;
  },

  generateAllContent: async (outlineId: string, totalWordCount: number = 40000): Promise<{ message: string; chapters_processed: number; chapters_failed: number; total_chapters: number; results: Array<{ chapter_id: string; chapter_title: string; status: string; word_count?: number; error?: string }> }> => {
    const response = await api.post(`/outlines/${outlineId}/generate-all-content?total_word_count=${totalWordCount}`);
    return response.data;
  },
};

// AI Agent API
export const agentApi = {
  chat: async (message: string, context?: {
    project_id?: string;
    chapter_id?: string;
    character_ids?: string[];
  }): Promise<{ response: string }> => {
    const response = await api.post('/agent/chat', {
      message,
      ...context,
    });
    return response.data;
  },

  health: async (): Promise<{ status: string; tools: string[] }> => {
    const response = await api.get('/agent/health');
    return response.data;
  },
};

export default api;
