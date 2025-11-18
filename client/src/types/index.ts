// API Types
export interface User {
  id: string;
  email: string;
  full_name: string | null;
  is_active: boolean;
  created_at: string;
  updated_at: string;
}

export interface Project {
  id: string;
  owner_id: string;
  title: string;
  description: string | null;
  genre: string | null;
  settings: Record<string, any>;
  created_at: string;
  updated_at: string;
}

export interface Chapter {
  id: string;
  project_id: string;
  outline_id: string | null;
  title: string;
  content: string;
  order: number;
  summary: string | null;
  word_count: number;
  act_number: number | null;
  outline_chapter_number: number | null;
  created_at: string;
  updated_at: string;
}

export interface Character {
  id: string;
  project_id: string;
  name: string;
  description: string | null;
  level: number;
  class_name: string | null;
  stats: Record<string, number>;
  skills: Array<{
    name: string;
    level: number;
    mana_cost?: number;
  }>;
  inventory: Array<{
    item: string;
    quantity: number;
    rarity?: string;
  }>;
  personality_traits: string | null;
  created_at: string;
  updated_at: string;
}

export interface Quest {
  id: string;
  project_id: string;
  title: string;
  description: string | null;
  objectives: Array<Record<string, any>>;
  status: 'not_started' | 'in_progress' | 'completed' | 'failed';
  rewards: Record<string, any>;
  prerequisites: string[];
  completed_at: string | null;
  created_at: string;
  updated_at: string;
}

export interface WorldState {
  id: string;
  project_id: string;
  name: string;
  description: string | null;
  state_data: Record<string, any>;
  rules: Record<string, any>;
  locations: Array<Record<string, any>>;
  factions: Array<Record<string, any>>;
  timeline: Array<Record<string, any>>;
  created_at: string;
  updated_at: string;
}

export interface CharacterState {
  character_id: string;
  name: string;
  level: number;
  class_name: string;
  stats: Record<string, number>;
  skills: Array<Record<string, any>>;
  inventory: Array<Record<string, any>>;
  personality_traits?: string;
}

export interface QuestState {
  quest_id: string;
  title: string;
  status: string;
  objectives: Array<Record<string, any>>;
}

export interface WorldStateRef {
  world_state_id: string;
  name: string;
  key_changes?: string;
}

export interface ChapterSnapshot {
  id: string;
  chapter_id: string;
  snapshot_type: 'start' | 'end';
  character_states: CharacterState[];
  quest_states: QuestState[];
  world_state_refs: WorldStateRef[];
  notes: string | null;
  created_at: string;
  updated_at: string;
}

// Auth types
export interface LoginRequest {
  username: string;
  password: string;
}

export interface RegisterRequest {
  email: string;
  password: string;
  full_name?: string;
}

export interface Outline {
  id: string;
  project_id: string;
  title: string;
  description: string | null;
  structure: Array<{
    type: string;
    title: string;
    description?: string;
    chapters?: Array<{
      number: number;
      title: string;
      summary: string;
      scenes?: Array<{
        title: string;
        description: string;
        characters?: string[];
        location?: string;
      }>;
      related_quests?: string[];
      character_development?: string;
    }>;
  }>;
  notes: string | null;
  version: string;
  created_at: string;
  updated_at: string;
}

export interface AuthResponse {
  access_token: string;
  token_type: string;
}

// Create types
export type ProjectCreate = Omit<Project, 'id' | 'owner_id' | 'created_at' | 'updated_at'>;
export type ChapterCreate = Omit<Chapter, 'id' | 'created_at' | 'updated_at'>;
export type CharacterCreate = Omit<Character, 'id' | 'created_at' | 'updated_at'>;
export type QuestCreate = Omit<Quest, 'id' | 'created_at' | 'updated_at' | 'completed_at'>;
export type WorldStateCreate = Omit<WorldState, 'id' | 'created_at' | 'updated_at'>;
export type OutlineCreate = Omit<Outline, 'id' | 'created_at' | 'updated_at'>;

// Update types (all fields optional except id)
export type ProjectUpdate = Partial<ProjectCreate>;
export type ChapterUpdate = Partial<ChapterCreate>;
export type CharacterUpdate = Partial<CharacterCreate>;
export type QuestUpdate = Partial<QuestCreate>;
export type WorldStateUpdate = Partial<WorldStateCreate>;
export type OutlineUpdate = Partial<OutlineCreate>;
