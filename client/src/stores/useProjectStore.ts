import { create } from 'zustand';
import {
  projectsApi,
  chaptersApi,
  charactersApi,
  questsApi,
  worldStatesApi,
  outlinesApi,
} from '../services/api';
import type {
  Project,
  ProjectCreate,
  Chapter,
  ChapterCreate,
  Character,
  CharacterCreate,
  Quest,
  QuestCreate,
  WorldState,
  WorldStateCreate,
  Outline,
  OutlineCreate,
} from '../types';

interface ProjectState {
  // Projects
  projects: Project[];
  currentProject: Project | null;

  // Project resources
  chapters: Chapter[];
  characters: Character[];
  quests: Quest[];
  worldStates: WorldState[];
  outlines: Outline[];

  // Loading states
  isLoading: boolean;
  error: string | null;

  // Project actions
  fetchProjects: () => Promise<void>;
  fetchProject: (id: string) => Promise<void>;
  createProject: (data: ProjectCreate) => Promise<Project>;
  deleteProject: (id: string) => Promise<void>;

  // Chapter actions
  fetchChapters: (projectId: string) => Promise<void>;
  createChapter: (data: ChapterCreate) => Promise<Chapter>;
  updateChapter: (id: string, data: Partial<ChapterCreate>) => Promise<void>;
  deleteChapter: (id: string) => Promise<void>;

  // Character actions
  fetchCharacters: (projectId: string) => Promise<void>;
  createCharacter: (data: CharacterCreate) => Promise<Character>;
  updateCharacter: (id: string, data: Partial<CharacterCreate>) => Promise<void>;
  deleteCharacter: (id: string) => Promise<void>;

  // Quest actions
  fetchQuests: (projectId: string) => Promise<void>;
  createQuest: (data: QuestCreate) => Promise<Quest>;
  updateQuest: (id: string, data: Partial<QuestCreate>) => Promise<void>;
  deleteQuest: (id: string) => Promise<void>;

  // World State actions
  fetchWorldStates: (projectId: string) => Promise<void>;
  createWorldState: (data: WorldStateCreate) => Promise<WorldState>;

  // Outline actions
  fetchOutlines: (projectId: string) => Promise<void>;
  createOutline: (data: OutlineCreate) => Promise<Outline>;
  generateOutlineWithAI: (projectId: string, prompt: string, numChapters?: number) => Promise<Outline>;
  deleteOutline: (id: string) => Promise<void>;

  // Utility
  clearError: () => void;
  setCurrentProject: (project: Project | null) => void;
}

export const useProjectStore = create<ProjectState>((set) => ({
  projects: [],
  currentProject: null,
  chapters: [],
  characters: [],
  quests: [],
  worldStates: [],
  outlines: [],
  isLoading: false,
  error: null,

  fetchProjects: async () => {
    set({ isLoading: true, error: null });
    try {
      const projects = await projectsApi.list();
      set({ projects, isLoading: false });
    } catch (error: any) {
      set({
        error: error.response?.data?.detail || 'Failed to fetch projects',
        isLoading: false,
      });
    }
  },

  fetchProject: async (id) => {
    set({ isLoading: true, error: null });
    try {
      const project = await projectsApi.get(id);
      set({ currentProject: project, isLoading: false });
    } catch (error: any) {
      set({
        error: error.response?.data?.detail || 'Failed to fetch project',
        isLoading: false,
      });
    }
  },

  createProject: async (data) => {
    set({ isLoading: true, error: null });
    try {
      const project = await projectsApi.create(data);
      set((state) => ({
        projects: [...state.projects, project],
        isLoading: false,
      }));
      return project;
    } catch (error: any) {
      set({
        error: error.response?.data?.detail || 'Failed to create project',
        isLoading: false,
      });
      throw error;
    }
  },

  deleteProject: async (id) => {
    try {
      await projectsApi.delete(id);
      set((state) => ({
        projects: state.projects.filter((p) => p.id !== id),
        currentProject: state.currentProject?.id === id ? null : state.currentProject,
      }));
    } catch (error: any) {
      set({
        error: error.response?.data?.detail || 'Failed to delete project',
      });
      throw error;
    }
  },

  fetchChapters: async (projectId) => {
    try {
      const chapters = await chaptersApi.listByProject(projectId);
      set({ chapters });
    } catch (error: any) {
      set({
        error: error.response?.data?.detail || 'Failed to fetch chapters',
      });
    }
  },

  createChapter: async (data) => {
    try {
      const chapter = await chaptersApi.create(data);
      set((state) => ({
        chapters: [...state.chapters, chapter],
      }));
      return chapter;
    } catch (error: any) {
      set({
        error: error.response?.data?.detail || 'Failed to create chapter',
      });
      throw error;
    }
  },

  updateChapter: async (id, data) => {
    try {
      const updatedChapter = await chaptersApi.update(id, data);
      set((state) => ({
        chapters: state.chapters.map((c) => (c.id === id ? updatedChapter : c)),
      }));
    } catch (error: any) {
      set({
        error: error.response?.data?.detail || 'Failed to update chapter',
      });
      throw error;
    }
  },

  deleteChapter: async (id) => {
    try {
      await chaptersApi.delete(id);
      set((state) => ({
        chapters: state.chapters.filter((c) => c.id !== id),
      }));
    } catch (error: any) {
      set({
        error: error.response?.data?.detail || 'Failed to delete chapter',
      });
      throw error;
    }
  },

  fetchCharacters: async (projectId) => {
    try {
      const characters = await charactersApi.listByProject(projectId);
      set({ characters });
    } catch (error: any) {
      set({
        error: error.response?.data?.detail || 'Failed to fetch characters',
      });
    }
  },

  createCharacter: async (data) => {
    try {
      const character = await charactersApi.create(data);
      set((state) => ({
        characters: [...state.characters, character],
      }));
      return character;
    } catch (error: any) {
      set({
        error: error.response?.data?.detail || 'Failed to create character',
      });
      throw error;
    }
  },

  updateCharacter: async (id, data) => {
    try {
      const updatedCharacter = await charactersApi.update(id, data);
      set((state) => ({
        characters: state.characters.map((c) => (c.id === id ? updatedCharacter : c)),
      }));
    } catch (error: any) {
      set({
        error: error.response?.data?.detail || 'Failed to update character',
      });
      throw error;
    }
  },

  deleteCharacter: async (id) => {
    try {
      await charactersApi.delete(id);
      set((state) => ({
        characters: state.characters.filter((c) => c.id !== id),
      }));
    } catch (error: any) {
      set({
        error: error.response?.data?.detail || 'Failed to delete character',
      });
      throw error;
    }
  },

  fetchQuests: async (projectId) => {
    try {
      const quests = await questsApi.listByProject(projectId);
      set({ quests });
    } catch (error: any) {
      set({
        error: error.response?.data?.detail || 'Failed to fetch quests',
      });
    }
  },

  createQuest: async (data) => {
    try {
      const quest = await questsApi.create(data);
      set((state) => ({
        quests: [...state.quests, quest],
      }));
      return quest;
    } catch (error: any) {
      set({
        error: error.response?.data?.detail || 'Failed to create quest',
      });
      throw error;
    }
  },

  updateQuest: async (id, data) => {
    try {
      const updatedQuest = await questsApi.update(id, data);
      set((state) => ({
        quests: state.quests.map((q) => (q.id === id ? updatedQuest : q)),
      }));
    } catch (error: any) {
      set({
        error: error.response?.data?.detail || 'Failed to update quest',
      });
      throw error;
    }
  },

  deleteQuest: async (id) => {
    try {
      await questsApi.delete(id);
      set((state) => ({
        quests: state.quests.filter((q) => q.id !== id),
      }));
    } catch (error: any) {
      set({
        error: error.response?.data?.detail || 'Failed to delete quest',
      });
      throw error;
    }
  },

  fetchWorldStates: async (projectId) => {
    try {
      const worldStates = await worldStatesApi.listByProject(projectId);
      set({ worldStates });
    } catch (error: any) {
      set({
        error: error.response?.data?.detail || 'Failed to fetch world states',
      });
    }
  },

  createWorldState: async (data) => {
    try {
      const worldState = await worldStatesApi.create(data);
      set((state) => ({
        worldStates: [...state.worldStates, worldState],
      }));
      return worldState;
    } catch (error: any) {
      set({
        error: error.response?.data?.detail || 'Failed to create world state',
      });
      throw error;
    }
  },

  fetchOutlines: async (projectId) => {
    try {
      const outlines = await outlinesApi.list(projectId);
      set({ outlines });
    } catch (error: any) {
      set({
        error: error.response?.data?.detail || 'Failed to fetch outlines',
      });
    }
  },

  createOutline: async (data) => {
    try {
      const outline = await outlinesApi.create(data);
      set((state) => ({
        outlines: [...state.outlines, outline],
      }));
      return outline;
    } catch (error: any) {
      set({
        error: error.response?.data?.detail || 'Failed to create outline',
      });
      throw error;
    }
  },

  generateOutlineWithAI: async (projectId, prompt, numChapters) => {
    try {
      const outline = await outlinesApi.generateWithAI(projectId, prompt, numChapters);
      set((state) => ({
        outlines: [...state.outlines, outline],
      }));
      return outline;
    } catch (error: any) {
      set({
        error: error.response?.data?.detail || 'Failed to generate outline with AI',
      });
      throw error;
    }
  },

  deleteOutline: async (id) => {
    try {
      await outlinesApi.delete(id);
      set((state) => ({
        outlines: state.outlines.filter((o) => o.id !== id),
      }));
    } catch (error: any) {
      set({
        error: error.response?.data?.detail || 'Failed to delete outline',
      });
      throw error;
    }
  },

  clearError: () => set({ error: null }),
  setCurrentProject: (project) => set({ currentProject: project }),
}));
