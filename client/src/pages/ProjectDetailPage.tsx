import React, { useEffect, useState } from 'react';
import { useParams, Link, useNavigate, useLocation } from 'react-router-dom';
import { useProjectStore } from '../stores/useProjectStore';
import { agentApi, outlinesApi, chaptersApi } from '../services/api';

export default function ProjectDetailPage() {
  const { id } = useParams<{ id: string }>();
  const navigate = useNavigate();
  const location = useLocation();
  const {
    currentProject,
    chapters,
    characters,
    quests,
    worldStates,
    outlines,
    fetchProject,
    fetchChapters,
    fetchCharacters,
    fetchQuests,
    fetchWorldStates,
    fetchOutlines,
    createChapter,
    deleteChapter,
    createCharacter,
    updateCharacter,
    deleteCharacter,
    createQuest,
    updateQuest,
    deleteQuest,
    createWorldState,
    createOutline,
    generateOutlineWithAI,
    deleteOutline,
    deleteProject,
  } = useProjectStore();

  // Initialize activeTab from navigation state, URL hash, or default
  const getInitialTab = (): 'chapters' | 'characters' | 'quests' | 'world' | 'outline' | 'ai' => {
    // Check if tab was passed via navigation state
    const stateTab = (location.state as any)?.tab;
    if (stateTab) {
      const validTabs = ['chapters', 'characters', 'quests', 'world', 'outline', 'ai'];
      if (validTabs.includes(stateTab)) {
        return stateTab;
      }
    }

    // Fall back to URL hash
    const hash = window.location.hash.replace('#', '');
    const validTabs = ['chapters', 'characters', 'quests', 'world', 'outline', 'ai'];
    return validTabs.includes(hash) ? hash as any : 'world';
  };

  const [activeTab, setActiveTab] = useState<'chapters' | 'characters' | 'quests' | 'world' | 'outline' | 'ai'>(getInitialTab());
  const [aiMessage, setAiMessage] = useState('');
  const [aiResponse, setAiResponse] = useState('');
  const [aiLoading, setAiLoading] = useState(false);

  // Collapsible state for outlines and acts
  const [collapsedOutlines, setCollapsedOutlines] = useState<Set<string>>(new Set());
  const [collapsedActs, setCollapsedActs] = useState<Set<string>>(new Set());

  // Toggle functions for collapsible sections
  const toggleOutline = (outlineId: string) => {
    setCollapsedOutlines((prev: Set<string>) => {
      const newSet = new Set(prev);
      if (newSet.has(outlineId)) {
        newSet.delete(outlineId);
      } else {
        newSet.add(outlineId);
      }
      return newSet;
    });
  };

  const toggleAct = (actKey: string) => {
    setCollapsedActs((prev: Set<string>) => {
      const newSet = new Set(prev);
      if (newSet.has(actKey)) {
        newSet.delete(actKey);
      } else {
        newSet.add(actKey);
      }
      return newSet;
    });
  };

  // Bulk generation progress state
  const [isGenerating, setIsGenerating] = useState(false);
  const [generationProgress, setGenerationProgress] = useState<{
    current: number;
    total: number;
    currentChapter: string;
    status: string;
    totalWords: number;
  } | null>(null);

  // Project verification state
  const [verificationResults, setVerificationResults] = useState<{
    overall_score: number;
    passed: boolean;
    results: Array<{
      agent_name: string;
      score: number;
      passed: boolean;
      message: string;
      suggestions: string[];
    }>;
    summary: {
      total_chapters: number;
      empty_chapters: number;
      total_words: number;
      min_required_words: number;
    };
  } | null>(null);

  // World State modal state
  const [showWorldStateModal, setShowWorldStateModal] = useState(false);
  const [worldStateMode, setWorldStateMode] = useState<'manual' | 'ai'>('manual');
  const [worldStateForm, setWorldStateForm] = useState({
    name: '',
    description: '',
    locations: [{ name: '', description: '', type: '' }],
    factions: [{ name: '', alignment: '', description: '' }],
    timeline: [{ date: '', event: '', description: '' }],
  });
  const [aiWorldPrompt, setAiWorldPrompt] = useState('');
  const [aiWorldLoading, setAiWorldLoading] = useState(false);

  // Character modal state
  const [showCharacterModal, setShowCharacterModal] = useState(false);
  const [characterMode, setCharacterMode] = useState<'manual' | 'ai'>('manual');
  const [editingCharacterId, setEditingCharacterId] = useState<string | null>(null);
  const [characterForm, setCharacterForm] = useState({
    name: '',
    description: '',
    level: 1,
    class_name: '',
    stats: { strength: 10, intelligence: 10, agility: 10, vitality: 10 },
    skills: [{ name: '', level: 1, mana_cost: 0 }],
    inventory: [{ item: '', quantity: 1, rarity: '' }],
    personality_traits: '',
  });
  const [aiCharacterPrompt, setAiCharacterPrompt] = useState('');
  const [aiCharacterLoading, setAiCharacterLoading] = useState(false);

  // Quest modal state
  const [showQuestModal, setShowQuestModal] = useState(false);
  const [questMode, setQuestMode] = useState<'manual' | 'ai'>('manual');
  const [editingQuestId, setEditingQuestId] = useState<string | null>(null);
  const [questForm, setQuestForm] = useState({
    title: '',
    description: '',
    objectives: [{ text: '', completed: false }],
    status: 'not_started' as 'not_started' | 'in_progress' | 'completed' | 'failed',
    rewards: { experience: 0, gold: 0, items: '' },
    prerequisites: [''],
  });
  const [aiQuestPrompt, setAiQuestPrompt] = useState('');
  const [aiQuestLoading, setAiQuestLoading] = useState(false);

  // Outline modal state
  const [showOutlineModal, setShowOutlineModal] = useState(false);
  const [outlineMode, setOutlineMode] = useState<'manual' | 'ai'>('manual');
  const [aiOutlinePrompt, setAiOutlinePrompt] = useState('');
  const [aiOutlineNumChapters, setAiOutlineNumChapters] = useState(10);
  const [aiOutlineLoading, setAiOutlineLoading] = useState(false);
  const [manualOutlineForm, setManualOutlineForm] = useState({
    title: '',
    description: '',
    notes: '',
    structure: [
      {
        type: 'act',
        title: 'Act 1',
        description: '',
        chapters: [
          {
            number: 1,
            title: '',
            summary: '',
            scenes: [],
            related_quests: [],
            character_development: '',
          },
        ],
      },
    ],
  });

  // Chapter modal state
  const [showChapterModal, setShowChapterModal] = useState(false);
  const [chapterForm, setChapterForm] = useState({
    title: '',
    summary: '',
    outline_id: null as string | null,
    act_number: null as number | null,
    outline_chapter_number: null as number | null,
    insertPosition: 'end' as 'beginning' | 'end' | 'after',
    insertAfterChapterId: null as string | null,
  });

  useEffect(() => {
    if (id) {
      fetchProject(id);
      fetchChapters(id);
      fetchCharacters(id);
      fetchQuests(id);
      fetchWorldStates(id);
      fetchOutlines(id);
    }
  }, [id]);

  const handleAiChat = async () => {
    if (!aiMessage.trim() || !id) return;
    setAiLoading(true);
    try {
      const result = await agentApi.chat(aiMessage, { project_id: id });
      setAiResponse(result.response);
    } catch (error) {
      console.error('AI chat error:', error);
      setAiResponse('Error communicating with AI agent');
    }
    setAiLoading(false);
  };

  const handleCreateChapter = () => {
    setShowChapterModal(true);
    setChapterForm({
      title: '',
      summary: '',
      outline_id: null,
      act_number: null,
      outline_chapter_number: null,
      insertPosition: 'end' as 'beginning' | 'end' | 'after',
      insertAfterChapterId: null as string | null,
    });
  };

  const handleChapterSubmit = async () => {
    if (!id || !chapterForm.title) return;

    // Calculate the order based on insert position
    let order = chapters.length; // Default: end

    if (chapterForm.insertPosition === 'beginning') {
      order = 0;
    } else if (chapterForm.insertPosition === 'after' && chapterForm.insertAfterChapterId) {
      const afterChapter = chapters.find((ch: any) => ch.id === chapterForm.insertAfterChapterId);
      if (afterChapter) {
        order = afterChapter.order + 1;
      }
    }

    await createChapter({
      project_id: id,
      title: chapterForm.title,
      content: '',
      order: order,
      summary: chapterForm.summary || null,
      word_count: 0,
      outline_id: chapterForm.outline_id,
      act_number: chapterForm.act_number,
      outline_chapter_number: chapterForm.outline_chapter_number,
    });

    setShowChapterModal(false);
    fetchChapters(id);
  };

  const handleCreateCharacter = () => {
    setEditingCharacterId(null);
    setShowCharacterModal(true);
    setCharacterMode('manual');
    setCharacterForm({
      name: '',
      description: '',
      level: 1,
      class_name: '',
      stats: { strength: 10, intelligence: 10, agility: 10, vitality: 10 },
      skills: [{ name: '', level: 1, mana_cost: 0 }],
      inventory: [{ item: '', quantity: 1, rarity: '' }],
      personality_traits: '',
    });
  };

  const handleEditCharacter = (character: any) => {
    setEditingCharacterId(character.id);
    setShowCharacterModal(true);
    setCharacterMode('manual');
    setCharacterForm({
      name: character.name,
      description: character.description || '',
      level: character.level,
      class_name: character.class_name || '',
      stats: character.stats,
      skills: character.skills.length > 0 ? character.skills : [{ name: '', level: 1, mana_cost: 0 }],
      inventory: character.inventory.length > 0 ? character.inventory : [{ item: '', quantity: 1, rarity: '' }],
      personality_traits: character.personality_traits || '',
    });
  };

  const handleDeleteCharacter = async (characterId: string, characterName: string) => {
    if (!window.confirm(`Are you sure you want to delete "${characterName}"?`)) {
      return;
    }
    try {
      await deleteCharacter(characterId);
    } catch (error) {
      console.error('Error deleting character:', error);
      alert('Failed to delete character');
    }
  };

  const handleManualCharacterSubmit = async () => {
    if (!id || !characterForm.name) return;

    const characterData = {
      name: characterForm.name,
      description: characterForm.description,
      level: characterForm.level,
      class_name: characterForm.class_name || 'Adventurer',
      stats: characterForm.stats,
      skills: characterForm.skills.filter(skill => skill.name),
      inventory: characterForm.inventory.filter(item => item.item),
      personality_traits: characterForm.personality_traits,
    };

    if (editingCharacterId) {
      await updateCharacter(editingCharacterId, characterData);
    } else {
      await createCharacter({
        project_id: id,
        ...characterData,
      });
    }

    setShowCharacterModal(false);
    setEditingCharacterId(null);
    fetchCharacters(id);
  };

  const handleAiCharacterGenerate = async () => {
    if (!id || !aiCharacterPrompt.trim()) return;
    setAiCharacterLoading(true);
    try {
      // Build context from existing world states
      let worldContext = '';
      if (worldStates.length > 0) {
        worldContext = '\n\nExisting World States to consider:\n';
        worldStates.forEach(ws => {
          worldContext += `\n**${ws.name}**\n${ws.description}\n`;
          if (ws.locations && ws.locations.length > 0) {
            worldContext += `Locations: ${ws.locations.map((l: any) => l.name).join(', ')}\n`;
          }
          if (ws.factions && ws.factions.length > 0) {
            worldContext += `Factions: ${ws.factions.map((f: any) => f.name).join(', ')}\n`;
          }
        });
        worldContext += '\nPlease ensure the character fits within this established world setting, including appropriate locations, factions, and lore.';
      }

      const result = await agentApi.chat(
        `Generate a detailed LitRPG character with the following requirements: ${aiCharacterPrompt}.${worldContext}
        Please provide a JSON response with this structure:
        {
          "name": "Character name",
          "description": "Character background and description",
          "level": 1,
          "class_name": "Class name",
          "stats": {"strength": 10, "intelligence": 10, "agility": 10, "vitality": 10},
          "skills": [{"name": "Skill name", "level": 1, "mana_cost": 10}],
          "inventory": [{"item": "Item name", "quantity": 1, "rarity": "common"}],
          "personality_traits": "Personality description"
        }`,
        { project_id: id }
      );

      // Try to parse JSON from AI response
      try {
        const jsonMatch = result.response.match(/\{[\s\S]*\}/);
        if (jsonMatch) {
          const characterData = JSON.parse(jsonMatch[0]);
          await createCharacter({
            project_id: id,
            name: characterData.name || 'Generated Character',
            description: characterData.description || '',
            level: characterData.level || 1,
            class_name: characterData.class_name || 'Adventurer',
            stats: characterData.stats || { strength: 10, intelligence: 10, agility: 10, vitality: 10 },
            skills: characterData.skills || [],
            inventory: characterData.inventory || [],
            personality_traits: characterData.personality_traits || '',
          });
          setShowCharacterModal(false);
          fetchCharacters(id);
        } else {
          alert('AI response was not in the expected format. Please try again or use manual mode.');
        }
      } catch (parseError) {
        alert('Failed to parse AI response. Please try again or use manual mode.');
      }
    } catch (error) {
      console.error('AI character generation error:', error);
      alert('Error generating character with AI');
    }
    setAiCharacterLoading(false);
  };

  const addSkill = () => {
    setCharacterForm({
      ...characterForm,
      skills: [...characterForm.skills, { name: '', level: 1, mana_cost: 0 }],
    });
  };

  const addInventoryItem = () => {
    setCharacterForm({
      ...characterForm,
      inventory: [...characterForm.inventory, { item: '', quantity: 1, rarity: '' }],
    });
  };

  const handleCreateQuest = () => {
    setEditingQuestId(null);
    setShowQuestModal(true);
    setQuestMode('manual');
    setQuestForm({
      title: '',
      description: '',
      objectives: [{ text: '', completed: false }],
      status: 'not_started',
      rewards: { experience: 0, gold: 0, items: '' },
      prerequisites: [''],
    });
  };

  const handleEditQuest = (quest: any) => {
    setEditingQuestId(quest.id);
    setShowQuestModal(true);
    setQuestMode('manual');
    setQuestForm({
      title: quest.title,
      description: quest.description || '',
      objectives: quest.objectives?.length > 0 ? quest.objectives : [{ text: '', completed: false }],
      status: quest.status || 'not_started',
      rewards: {
        experience: quest.rewards?.experience || 0,
        gold: quest.rewards?.gold || 0,
        items: quest.rewards?.items?.[0] || '',
      },
      prerequisites: quest.prerequisites?.length > 0 ? quest.prerequisites : [''],
    });
  };

  const handleDeleteQuest = async (questId: string, questTitle: string) => {
    if (!window.confirm(`Are you sure you want to delete "${questTitle}"?`)) {
      return;
    }
    try {
      await deleteQuest(questId);
    } catch (error) {
      console.error('Error deleting quest:', error);
      alert('Failed to delete quest');
    }
  };

  const handleManualQuestSubmit = async () => {
    if (!id || !questForm.title) return;

    const questData = {
      title: questForm.title,
      description: questForm.description,
      objectives: questForm.objectives.filter(obj => obj.text),
      status: questForm.status,
      rewards: {
        ...questForm.rewards,
        items: questForm.rewards.items ? [questForm.rewards.items] : [],
      },
      prerequisites: questForm.prerequisites.filter(p => p),
    };

    if (editingQuestId) {
      await updateQuest(editingQuestId, questData);
    } else {
      await createQuest({
        project_id: id,
        ...questData,
      });
    }

    setShowQuestModal(false);
    setEditingQuestId(null);
    fetchQuests(id);
  };

  const handleAiQuestGenerate = async () => {
    if (!id || !aiQuestPrompt.trim()) return;
    setAiQuestLoading(true);
    try {
      // Build context from existing world states and characters
      let contextInfo = '';

      if (worldStates.length > 0) {
        contextInfo += '\n\nExisting World States:\n';
        worldStates.forEach(ws => {
          contextInfo += `\n**${ws.name}**\n${ws.description}\n`;
          if (ws.locations && ws.locations.length > 0) {
            contextInfo += `Locations: ${ws.locations.map((l: any) => l.name).join(', ')}\n`;
          }
          if (ws.factions && ws.factions.length > 0) {
            contextInfo += `Factions: ${ws.factions.map((f: any) => f.name).join(', ')}\n`;
          }
        });
      }

      if (characters.length > 0) {
        contextInfo += '\n\nExisting Characters:\n';
        characters.forEach(char => {
          contextInfo += `- ${char.name} (Level ${char.level} ${char.class_name}): ${char.description}\n`;
        });
        contextInfo += '\nPlease consider these characters when designing quest objectives, rewards, and story.';
      }

      if (contextInfo) {
        contextInfo += '\n\nEnsure the quest fits within this established world and involves or references these existing elements.';
      }

      const result = await agentApi.chat(
        `Generate a detailed quest with the following requirements: ${aiQuestPrompt}.${contextInfo}
        Please provide a JSON response with this structure:
        {
          "title": "Quest title",
          "description": "Quest description and story",
          "objectives": [{"text": "Objective description", "completed": false}],
          "status": "not_started",
          "rewards": {"experience": 100, "gold": 50, "items": ["Item name"]},
          "prerequisites": ["Prerequisite quest or requirement"]
        }`,
        { project_id: id }
      );

      // Try to parse JSON from AI response
      try {
        console.log('[Quest AI] Raw AI response:', result.response);

        // Remove markdown code blocks if present
        let cleanedResponse = result.response;
        if (cleanedResponse.includes('```')) {
          const codeBlockMatch = cleanedResponse.match(/```(?:json)?\s*([\s\S]*?)```/);
          if (codeBlockMatch) {
            cleanedResponse = codeBlockMatch[1];
          }
        }

        // Extract JSON object
        const jsonMatch = cleanedResponse.match(/\{[\s\S]*\}/);
        if (jsonMatch) {
          // Remove trailing commas before closing brackets
          let jsonStr = jsonMatch[0].replace(/,(\s*[}\]])/g, '$1');
          console.log('[Quest AI] Extracted JSON:', jsonStr);

          const questData = JSON.parse(jsonStr);
          console.log('[Quest AI] Parsed quest data:', questData);

          await createQuest({
            project_id: id,
            title: questData.title || 'Generated Quest',
            description: questData.description || '',
            objectives: questData.objectives || [],
            status: questData.status || 'not_started',
            rewards: questData.rewards || {},
            prerequisites: questData.prerequisites || [],
          });
          setShowQuestModal(false);
          fetchQuests(id);
        } else {
          console.error('[Quest AI] No JSON found in response');
          alert('AI response was not in the expected format. Please try again or use manual mode.');
        }
      } catch (parseError) {
        console.error('[Quest AI] Parse error:', parseError);
        console.error('[Quest AI] Failed response:', result.response);
        alert(`Failed to parse AI response: ${parseError instanceof Error ? parseError.message : 'Unknown error'}. Please try again or use manual mode.`);
      }
    } catch (error) {
      console.error('AI quest generation error:', error);
      alert('Error generating quest with AI');
    }
    setAiQuestLoading(false);
  };

  const addObjective = () => {
    setQuestForm({
      ...questForm,
      objectives: [...questForm.objectives, { text: '', completed: false }],
    });
  };

  const addPrerequisite = () => {
    setQuestForm({
      ...questForm,
      prerequisites: [...questForm.prerequisites, ''],
    });
  };

  const handleCreateWorldState = () => {
    setShowWorldStateModal(true);
    setWorldStateMode('manual');
    setWorldStateForm({
      name: '',
      description: '',
      locations: [{ name: '', description: '', type: '' }],
      factions: [{ name: '', alignment: '', description: '' }],
      timeline: [{ date: '', event: '', description: '' }],
    });
  };

  const handleManualSubmit = async () => {
    if (!id || !worldStateForm.name) return;
    await createWorldState({
      project_id: id,
      name: worldStateForm.name,
      description: worldStateForm.description,
      locations: worldStateForm.locations.filter(loc => loc.name),
      factions: worldStateForm.factions.filter(fac => fac.name),
      timeline: worldStateForm.timeline.filter(evt => evt.event),
      rules: {},
      state_data: {},
    });
    setShowWorldStateModal(false);
    fetchWorldStates(id);
  };

  const handleAiGenerate = async () => {
    if (!id || !aiWorldPrompt.trim()) return;
    setAiWorldLoading(true);
    try {
      const result = await agentApi.chat(
        `Generate a detailed world state with the following requirements: ${aiWorldPrompt}.
        Please provide a JSON response with this structure:
        {
          "name": "World name",
          "description": "Detailed description",
          "locations": [{"name": "Location name", "description": "Description", "type": "city/dungeon/wilderness/etc"}],
          "factions": [{"name": "Faction name", "alignment": "alignment", "description": "Description"}],
          "timeline": [{"date": "Year/Date", "event": "Event name", "description": "Description"}]
        }`,
        { project_id: id }
      );

      // Try to parse JSON from AI response
      try {
        const jsonMatch = result.response.match(/\{[\s\S]*\}/);
        if (jsonMatch) {
          const worldData = JSON.parse(jsonMatch[0]);
          await createWorldState({
            project_id: id,
            name: worldData.name || 'Generated World',
            description: worldData.description || '',
            locations: worldData.locations || [],
            factions: worldData.factions || [],
            timeline: worldData.timeline || [],
            rules: {},
            state_data: {},
          });
          setShowWorldStateModal(false);
          fetchWorldStates(id);
        } else {
          alert('AI response was not in the expected format. Please try again or use manual mode.');
        }
      } catch (parseError) {
        alert('Failed to parse AI response. Please try again or use manual mode.');
      }
    } catch (error) {
      console.error('AI world generation error:', error);
      alert('Error generating world with AI');
    }
    setAiWorldLoading(false);
  };

  const addLocation = () => {
    setWorldStateForm({
      ...worldStateForm,
      locations: [...worldStateForm.locations, { name: '', description: '', type: '' }],
    });
  };

  const addFaction = () => {
    setWorldStateForm({
      ...worldStateForm,
      factions: [...worldStateForm.factions, { name: '', alignment: '', description: '' }],
    });
  };

  const addTimelineEvent = () => {
    setWorldStateForm({
      ...worldStateForm,
      timeline: [...worldStateForm.timeline, { date: '', event: '', description: '' }],
    });
  };

  const handleAiOutlineGenerate = async () => {
    if (!id || !aiOutlinePrompt.trim()) return;
    setAiOutlineLoading(true);
    try {
      await generateOutlineWithAI(id, aiOutlinePrompt, aiOutlineNumChapters);
      setShowOutlineModal(false);
      setAiOutlinePrompt('');
      setAiOutlineNumChapters(10); // Reset to default
      await fetchOutlines(id); // Refresh the outlines list
    } catch (error: any) {
      console.error('AI outline generation error:', error);
      const errorMessage = error.response?.data?.detail || error.message || 'Error generating outline with AI';
      alert(errorMessage);
    }
    setAiOutlineLoading(false);
  };

  const handleGenerateChaptersFromOutline = async (outlineId: string) => {
    if (!id) return;
    try {
      const result = await outlinesApi.generateChapters(outlineId);
      alert(`Successfully created ${result.chapters_created} chapters from outline`);
      await fetchChapters(id);
    } catch (error) {
      console.error('Generate chapters error:', error);
      alert('Error generating chapters from outline');
    }
  };

  const handleGenerateAllEmptyChapters = async () => {
    if (!id) return;

    // Count empty chapters
    const emptyChapters = chapters.filter(ch => !ch.content || ch.content.trim().length < 100);

    if (emptyChapters.length === 0) {
      alert('No empty chapters found. All chapters already have content.');
      return;
    }

    // Prompt for minimum total word count
    const wordCountInput = window.prompt(
      `Generate AI content for all ${emptyChapters.length} empty chapters in this project.\n\n` +
      `Enter the minimum total word count for the entire book:\n` +
      `(The system will ensure the book reaches at least this word count)\n\n` +
      `Default: 40000 words (publishing industry standard)`,
      '40000'
    );

    if (wordCountInput === null) return; // User cancelled

    const minTotalWords = parseInt(wordCountInput) || 40000;

    if (minTotalWords < 500) {
      alert('Minimum total word count must be at least 500 words.');
      return;
    }

    const confirmGenerate = window.confirm(
      `This will generate AI content for ${emptyChapters.length} empty chapters.\n\n` +
      `Minimum total book word count: ${minTotalWords.toLocaleString()} words\n` +
      `Empty chapters: ${emptyChapters.length}\n\n` +
      `This may take several minutes depending on the number of chapters.\n\nContinue?`
    );

    if (!confirmGenerate) return;

    // Initialize streaming
    setIsGenerating(true);
    setGenerationProgress(null);

    const token = localStorage.getItem('access_token');
    const eventSource = new EventSource(
      `http://localhost:8000/api/chapters/project/${id}/generate-all-empty-stream?min_total_words=${minTotalWords}&token=${token}`
    );

    eventSource.addEventListener('start', (event) => {
      const data = JSON.parse(event.data);
      setGenerationProgress({
        current: 0,
        total: data.total_chapters,
        currentChapter: 'Starting...',
        status: 'initializing',
        totalWords: 0,
      });
    });

    eventSource.addEventListener('progress', (event) => {
      const data = JSON.parse(event.data);
      setGenerationProgress({
        current: data.current,
        total: data.total,
        currentChapter: data.chapter_title,
        status: 'generating',
        totalWords: data.current_total || data.total_words || 0,
      });

      // Refresh chapters list when a chapter is completed
      if (data.status === 'completed' && data.chapter_id) {
        fetchChapters(id);
      }
    });

    eventSource.addEventListener('verification', (event) => {
      const verification = JSON.parse(event.data);
      console.log('Project Verification Results:', verification);

      // Store verification for display in complete event
      (window as any).__lastVerification = verification;
    });

    eventSource.addEventListener('complete', (event) => {
      const data = JSON.parse(event.data);
      eventSource.close();
      setIsGenerating(false);
      setGenerationProgress(null);

      // Get verification results
      const verification = data.verification || (window as any).__lastVerification;
      const overallScore = verification?.overall?.score || 0;
      const qualityTier = verification?.overall?.details?.quality_tier || 'Unknown';
      const passed = verification?.overall?.passed || false;

      // Build quality report
      let qualityReport = '';
      if (verification) {
        qualityReport = `\n\n📊 Quality Report:\n` +
          `Score: ${(overallScore * 100).toFixed(1)}% (${qualityTier})\n` +
          `Status: ${passed ? '✓ PASSED' : '✗ NEEDS IMPROVEMENT'}\n`;

        // Add failed agents if any
        const failedAgents = verification.individual_results?.filter((r: any) => !r.passed) || [];
        if (failedAgents.length > 0) {
          qualityReport += `\nIssues Found:\n`;
          failedAgents.forEach((agent: any) => {
            qualityReport += `• ${agent.agent_name}: ${agent.issues?.[0] || 'Failed validation'}\n`;
          });
        }
      }

      if (data.failed_chapters && data.failed_chapters.length > 0) {
        alert(
          `Generation completed with some errors:\n` +
          `✓ ${data.generated_count} chapters generated successfully\n` +
          `✗ ${data.failed_count} chapters failed\n\n` +
          `Final total words: ${data.final_total_words.toLocaleString()}\n` +
          `Generated words: ${data.generated_words.toLocaleString()}\n` +
          qualityReport +
          `\nCheck the console for details.`
        );
        console.log('Failed chapters:', data.failed_chapters);
        if (verification) console.log('Verification details:', verification);
      } else {
        alert(
          `Successfully generated content for ${data.generated_count} chapters!\n\n` +
          `Final total words: ${data.final_total_words.toLocaleString()}\n` +
          `Generated words: ${data.generated_words.toLocaleString()}\n` +
          qualityReport +
          `\nYou can now review and edit the generated content.`
        );
        if (verification) console.log('Verification details:', verification);
      }

      // Clean up
      delete (window as any).__lastVerification;
      fetchChapters(id);
    });

    eventSource.addEventListener('error', (event: any) => {
      console.error('SSE error:', event);
      eventSource.close();
      setIsGenerating(false);
      setGenerationProgress(null);
      alert('Connection error during chapter generation. Please try again.');
    });
  };

  const handleDeleteAllChapters = async () => {
    if (!id) return;

    const chapterCount = chapters.length;

    if (chapterCount === 0) {
      alert('No chapters to delete.');
      return;
    }

    const confirmDelete = window.confirm(
      `⚠️ WARNING: This will permanently delete ALL ${chapterCount} chapters from this project!\n\n` +
      `This action CANNOT be undone.\n\n` +
      `Are you absolutely sure you want to delete all chapters?`
    );

    if (!confirmDelete) return;

    // Double confirmation for safety
    const doubleConfirm = window.confirm(
      `Final confirmation:\n\n` +
      `Delete ${chapterCount} chapters permanently?\n\n` +
      `Click OK to DELETE ALL CHAPTERS or Cancel to abort.`
    );

    if (!doubleConfirm) return;

    try {
      const result = await chaptersApi.deleteAllByProject(id);
      alert(result.message);
      await fetchChapters(id);
    } catch (error) {
      console.error('Error deleting all chapters:', error);
      alert('Failed to delete chapters. Please try again.');
    }
  };

  const handleManualOutlineSubmit = async () => {
    if (!id || !manualOutlineForm.title.trim()) {
      alert('Please provide a title for the outline');
      return;
    }
    try {
      await createOutline({
        project_id: id,
        title: manualOutlineForm.title,
        description: manualOutlineForm.description,
        structure: manualOutlineForm.structure,
        notes: manualOutlineForm.notes,
        version: '1.0',
      });
      setShowOutlineModal(false);
      // Reset form
      setManualOutlineForm({
        title: '',
        description: '',
        notes: '',
        structure: [
          {
            type: 'act',
            title: 'Act 1',
            description: '',
            chapters: [
              {
                number: 1,
                title: '',
                summary: '',
                scenes: [],
                related_quests: [],
                character_development: '',
              },
            ],
          },
        ],
      });
      await fetchOutlines(id);
    } catch (error) {
      console.error('Manual outline creation error:', error);
      alert('Error creating outline');
    }
  };

  const addAct = () => {
    const newActNumber = manualOutlineForm.structure.length + 1;
    setManualOutlineForm({
      ...manualOutlineForm,
      structure: [
        ...manualOutlineForm.structure,
        {
          type: 'act',
          title: `Act ${newActNumber}`,
          description: '',
          chapters: [],
        },
      ],
    });
  };

  const addChapter = (actIndex: number) => {
    const newStructure = [...manualOutlineForm.structure];
    const act = newStructure[actIndex];
    const newChapterNumber = act.chapters ? act.chapters.length + 1 : 1;
    if (!act.chapters) {
      act.chapters = [];
    }
    act.chapters.push({
      number: newChapterNumber,
      title: '',
      summary: '',
      scenes: [],
      related_quests: [],
      character_development: '',
    });
    setManualOutlineForm({ ...manualOutlineForm, structure: newStructure });
  };

  const updateAct = (actIndex: number, field: string, value: string) => {
    const newStructure = [...manualOutlineForm.structure];
    (newStructure[actIndex] as any)[field] = value;
    setManualOutlineForm({ ...manualOutlineForm, structure: newStructure });
  };

  const updateChapter = (actIndex: number, chapterIndex: number, field: string, value: string) => {
    const newStructure = [...manualOutlineForm.structure];
    const chapter = newStructure[actIndex].chapters![chapterIndex];
    (chapter as any)[field] = value;
    setManualOutlineForm({ ...manualOutlineForm, structure: newStructure });
  };

  const removeAct = (actIndex: number) => {
    const newStructure = manualOutlineForm.structure.filter((_, i) => i !== actIndex);
    setManualOutlineForm({ ...manualOutlineForm, structure: newStructure });
  };

  const removeChapter = (actIndex: number, chapterIndex: number) => {
    const newStructure = [...manualOutlineForm.structure];
    newStructure[actIndex].chapters = newStructure[actIndex].chapters!.filter((_, i) => i !== chapterIndex);
    setManualOutlineForm({ ...manualOutlineForm, structure: newStructure });
  };

  const handleDeleteProject = async () => {
    if (!id) return;

    const confirmDelete = window.confirm(
      `Are you sure you want to delete "${currentProject?.title}" and all its related data? This action cannot be undone.`
    );

    if (!confirmDelete) return;

    try {
      await deleteProject(id);
      navigate('/projects');
    } catch (error) {
      console.error('Error deleting project:', error);
      alert('Failed to delete project');
    }
  };

  if (!currentProject) {
    return <div>Loading...</div>;
  }

  return (
    <div>
      <div className="mb-8">
        <div className="flex justify-between items-start">
          <div className="flex-1">
            <h1 className="text-3xl font-bold text-gray-800">{currentProject.title}</h1>
            <p className="text-gray-600 mt-2">{currentProject.description}</p>
            <span className="inline-block mt-2 text-sm text-indigo-600 font-medium">
              {currentProject.genre}
            </span>
          </div>
          <button
            onClick={handleDeleteProject}
            className="ml-4 bg-red-600 text-white px-4 py-2 rounded hover:bg-red-700 transition-colors"
            title="Delete Project"
          >
            Delete Project
          </button>
        </div>
      </div>

      <div className="border-b border-gray-200 mb-6">
        <nav className="flex space-x-8">
          {['world', 'characters', 'quests', 'outline', 'chapters', 'ai'].map((tab) => {
            // Calculate completion status for progress indicators
            let hasItems = false;
            let itemCount = 0;
            if (tab === 'world') {
              hasItems = worldStates.length > 0;
              itemCount = worldStates.length;
            } else if (tab === 'characters') {
              hasItems = characters.length > 0;
              itemCount = characters.length;
            } else if (tab === 'quests') {
              hasItems = quests.length > 0;
              itemCount = quests.length;
            } else if (tab === 'outline') {
              hasItems = outlines.length > 0;
              itemCount = outlines.length;
            } else if (tab === 'chapters') {
              hasItems = chapters.length > 0;
              itemCount = chapters.length;
            }

            return (
              <button
                key={tab}
                onClick={() => setActiveTab(tab as any)}
                className={`py-4 px-1 border-b-2 font-medium text-sm flex items-center gap-2 ${
                  activeTab === tab
                    ? 'border-indigo-500 text-indigo-600'
                    : 'border-transparent text-gray-500 hover:text-gray-700 hover:border-gray-300'
                }`}
              >
                {tab === 'world' ? 'World States' : tab === 'outline' ? 'Book Outline' : tab.charAt(0).toUpperCase() + tab.slice(1)}
                {tab !== 'ai' && (
                  <span className={`text-xs px-2 py-0.5 rounded-full ${
                    hasItems
                      ? 'bg-green-100 text-green-700'
                      : 'bg-gray-100 text-gray-500'
                  }`}>
                    {hasItems ? `✓ ${itemCount}` : '○'}
                  </span>
                )}
              </button>
            );
          })}
        </nav>
      </div>

      {activeTab === 'chapters' && (
        <div>
          <div className="flex justify-between items-center mb-4">
            <h2 className="text-2xl font-bold">Chapters</h2>
            <div className="flex gap-2">
              <button
                onClick={handleGenerateAllEmptyChapters}
                className="bg-purple-600 text-white px-4 py-2 rounded hover:bg-purple-700"
              >
                Generate All Empty Chapters
              </button>
              <button
                onClick={handleDeleteAllChapters}
                className="bg-red-600 text-white px-4 py-2 rounded hover:bg-red-700"
              >
                Delete All Chapters
              </button>
              <button
                onClick={handleCreateChapter}
                className="bg-indigo-600 text-white px-4 py-2 rounded hover:bg-indigo-700"
              >
                Add Chapter
              </button>
            </div>
          </div>

          {/* Progress UI for bulk generation */}
          {isGenerating && generationProgress && (
            <div className="mb-6 bg-indigo-50 border-2 border-indigo-200 rounded-lg p-6">
              <div className="flex items-center justify-between mb-4">
                <h3 className="text-lg font-semibold text-indigo-900">
                  Generating Chapters...
                </h3>
                <span className="text-sm text-indigo-600 font-medium">
                  {generationProgress.current} / {generationProgress.total}
                </span>
              </div>

              {/* Progress Bar */}
              <div className="w-full bg-indigo-100 rounded-full h-3 mb-4 overflow-hidden">
                <div
                  className="bg-indigo-600 h-3 rounded-full transition-all duration-300 ease-out"
                  style={{ width: `${(generationProgress.current / generationProgress.total) * 100}%` }}
                />
              </div>

              {/* Current Chapter & Stats */}
              <div className="space-y-2">
                <p className="text-sm text-indigo-800">
                  <span className="font-medium">Current:</span> {generationProgress.currentChapter}
                </p>
                <p className="text-sm text-indigo-700">
                  <span className="font-medium">Total words generated:</span> {generationProgress.totalWords.toLocaleString()}
                </p>
                <p className="text-xs text-indigo-600 italic">
                  This may take several minutes. Please don't close this page.
                </p>
              </div>
            </div>
          )}

          {/* Verification Results UI */}
          {verificationResults && (
            <div className={`mb-6 border-2 rounded-lg p-6 ${
              verificationResults.passed
                ? 'bg-green-50 border-green-200'
                : 'bg-yellow-50 border-yellow-200'
            }`}>
              <div className="flex items-center justify-between mb-4">
                <h3 className={`text-lg font-semibold ${
                  verificationResults.passed ? 'text-green-900' : 'text-yellow-900'
                }`}>
                  {verificationResults.passed ? '✓ Project Validation Passed' : '⚠ Project Needs Improvement'}
                </h3>
                <button
                  onClick={() => setVerificationResults(null)}
                  className="text-gray-500 hover:text-gray-700"
                >
                  ✕
                </button>
              </div>

              {/* Overall Score */}
              <div className="mb-4">
                <div className="flex items-center justify-between mb-2">
                  <span className="text-sm font-medium text-gray-700">Overall Score</span>
                  <span className={`text-lg font-bold ${
                    verificationResults.overall_score >= 80 ? 'text-green-600' :
                    verificationResults.overall_score >= 60 ? 'text-yellow-600' : 'text-red-600'
                  }`}>
                    {verificationResults.overall_score}/100
                  </span>
                </div>
                <div className="w-full bg-gray-200 rounded-full h-2 overflow-hidden">
                  <div
                    className={`h-2 rounded-full transition-all duration-300 ${
                      verificationResults.overall_score >= 80 ? 'bg-green-600' :
                      verificationResults.overall_score >= 60 ? 'bg-yellow-600' : 'bg-red-600'
                    }`}
                    style={{ width: `${verificationResults.overall_score}%` }}
                  />
                </div>
              </div>

              {/* Summary Stats */}
              <div className="grid grid-cols-2 gap-4 mb-4 p-4 bg-white rounded border border-gray-200">
                <div>
                  <p className="text-xs text-gray-500">Total Chapters</p>
                  <p className="text-lg font-semibold text-gray-900">{verificationResults.summary.total_chapters}</p>
                </div>
                <div>
                  <p className="text-xs text-gray-500">Total Words</p>
                  <p className="text-lg font-semibold text-gray-900">{verificationResults.summary.total_words.toLocaleString()}</p>
                </div>
                <div>
                  <p className="text-xs text-gray-500">Empty Chapters</p>
                  <p className={`text-lg font-semibold ${
                    verificationResults.summary.empty_chapters === 0 ? 'text-green-600' : 'text-red-600'
                  }`}>
                    {verificationResults.summary.empty_chapters}
                  </p>
                </div>
                <div>
                  <p className="text-xs text-gray-500">Required Words</p>
                  <p className="text-lg font-semibold text-gray-900">{verificationResults.summary.min_required_words.toLocaleString()}</p>
                </div>
              </div>

              {/* Agent Results */}
              <div className="space-y-3">
                {verificationResults.results.map((result, idx) => (
                  <div key={idx} className={`p-4 rounded border ${
                    result.passed ? 'bg-green-50 border-green-200' : 'bg-red-50 border-red-200'
                  }`}>
                    <div className="flex items-start justify-between mb-2">
                      <div className="flex-1">
                        <div className="flex items-center gap-2 mb-1">
                          <span className={`text-lg ${result.passed ? 'text-green-600' : 'text-red-600'}`}>
                            {result.passed ? '✓' : '✗'}
                          </span>
                          <h4 className="font-medium text-gray-900">{result.agent_name}</h4>
                        </div>
                        <p className="text-sm text-gray-700">{result.message}</p>
                      </div>
                      <span className={`text-sm font-semibold px-2 py-1 rounded ${
                        result.score >= 80 ? 'bg-green-100 text-green-700' :
                        result.score >= 60 ? 'bg-yellow-100 text-yellow-700' : 'bg-red-100 text-red-700'
                      }`}>
                        {result.score}/100
                      </span>
                    </div>

                    {result.suggestions && result.suggestions.length > 0 && (
                      <div className="mt-2 pl-6">
                        <p className="text-xs font-medium text-gray-600 mb-1">Suggestions:</p>
                        <ul className="list-disc list-inside text-xs text-gray-600 space-y-1">
                          {result.suggestions.map((suggestion, sIdx) => (
                            <li key={sIdx}>{suggestion}</li>
                          ))}
                        </ul>
                      </div>
                    )}
                  </div>
                ))}
              </div>
            </div>
          )}

          <div className="space-y-6">
            {(() => {
              // Group chapters by outline
              const chaptersByOutline = chapters.reduce((acc, chapter) => {
                const key = chapter.outline_id || 'manual';
                if (!acc[key]) acc[key] = [];
                acc[key].push(chapter);
                return acc;
              }, {} as Record<string, typeof chapters>);

              // Group chapters by act within each outline
              const groupedChapters = Object.entries(chaptersByOutline).map(([outlineId, outlineChapters]) => {
                const outline = outlines.find(o => o.id === outlineId);
                const chaptersByAct = outlineChapters.reduce((acc, chapter) => {
                  const actKey = chapter.act_number !== null ? `act_${chapter.act_number}` : 'no_act';
                  if (!acc[actKey]) acc[actKey] = [];
                  acc[actKey].push(chapter);
                  return acc;
                }, {} as Record<string, typeof chapters>);

                return { outlineId, outline, chaptersByAct, outlineChapters };
              });

              return groupedChapters.map(({ outlineId, outline, chaptersByAct, outlineChapters }) => {
                // Calculate totals for this outline
                const totalWordCount = outlineChapters.reduce((sum, chapter) => sum + (chapter.word_count || 0), 0);

                const isCollapsed = collapsedOutlines.has(outlineId);

                return (
                <div key={outlineId} className="bg-white rounded-lg shadow-md border-2 border-gray-200">
                  {/* Outline Header */}
                  <div
                    className="bg-gradient-to-r from-indigo-50 to-purple-50 px-6 py-4 border-b-2 border-indigo-200 cursor-pointer hover:from-indigo-100 hover:to-purple-100 transition-colors"
                    onClick={() => toggleOutline(outlineId)}
                  >
                    <div className="flex items-center gap-2">
                      <span className="text-lg text-gray-600">{isCollapsed ? '▶' : '▼'}</span>
                      <span className="text-2xl">{outlineId === 'manual' ? '📝' : '📖'}</span>
                      <h3 className="text-lg font-bold text-gray-800">
                        {outlineId === 'manual' ? 'Manual Chapters (No Outline)' : `From Outline: "${outline?.title}"`}
                      </h3>
                      <span className="ml-auto text-sm text-gray-600">
                        {outlineChapters.length} chapter{outlineChapters.length !== 1 ? 's' : ''}
                      </span>
                    </div>
                    {!isCollapsed && outline?.description && (
                      <p className="text-sm text-gray-600 mt-1">{outline.description}</p>
                    )}
                    {/* Totals Row */}
                    {!isCollapsed && (
                      <div className="flex items-center gap-4 mt-3 pt-3 border-t border-indigo-200">
                        <div className="flex items-center gap-2">
                          <span className="text-sm font-semibold text-indigo-700">Total Words:</span>
                          <span className="text-sm text-gray-700">{totalWordCount.toLocaleString()}</span>
                        </div>
                      </div>
                    )}
                  </div>

                  {/* Chapters grouped by Act */}
                  {!isCollapsed && (
                  <div className="p-4">
                    {outlineId === 'manual' ? (
                      // Manual chapters - no act grouping
                      <div className="space-y-3">
                        {outlineChapters
                          .sort((a, b) => a.order - b.order)
                          .map((chapter) => (
                            <div
                              key={chapter.id}
                              className="bg-gray-50 p-4 rounded-lg border border-gray-200 hover:border-indigo-300 transition-colors"
                            >
                              <div className="flex justify-between items-start">
                                <Link
                                  to={`/projects/${id}/chapters/${chapter.id}`}
                                  className="flex-1"
                                >
                                  <h4 className="font-semibold text-gray-900 hover:text-indigo-600">
                                    {chapter.title}
                                  </h4>
                                  {chapter.summary && (
                                    <p className="text-sm text-gray-600 mt-1">{chapter.summary}</p>
                                  )}
                                  <div className="flex items-center gap-3 mt-2">
                                    <span className="text-xs text-gray-500">{chapter.word_count} words</span>
                                  </div>
                                </Link>
                                <button
                                  onClick={() => {
                                    if (window.confirm(`Are you sure you want to delete "${chapter.title}"?`)) {
                                      deleteChapter(chapter.id);
                                    }
                                  }}
                                  className="ml-4 text-red-600 hover:text-red-800 text-sm font-medium"
                                >
                                  Delete
                                </button>
                              </div>
                            </div>
                          ))}
                      </div>
                    ) : (
                      // Outline chapters - grouped by act
                      <div className="space-y-4">
                        {Object.entries(chaptersByAct)
                          .sort(([actKeyA], [actKeyB]) => {
                            if (actKeyA === 'no_act') return 1;
                            if (actKeyB === 'no_act') return -1;
                            const actNumA = parseInt(actKeyA.replace('act_', ''));
                            const actNumB = parseInt(actKeyB.replace('act_', ''));
                            return actNumA - actNumB;
                          })
                          .map(([actKey, actChapters]) => {
                            const actNumber = actKey === 'no_act' ? null : parseInt(actKey.replace('act_', ''));
                            const actInfo = outline?.structure?.find((s, idx) =>
                              actNumber !== null && (s.type === 'act' && idx + 1 === actNumber)
                            );
                            const actCollapseKey = `${outlineId}_${actKey}`;
                            const isActCollapsed = collapsedActs.has(actCollapseKey);

                            return (
                              <div key={actKey} className="border-l-4 border-indigo-400 pl-4">
                                <div
                                  className="flex items-center gap-2 cursor-pointer hover:bg-indigo-50 -ml-4 pl-4 py-1 rounded transition-colors"
                                  onClick={() => toggleAct(actCollapseKey)}
                                >
                                  <span className="text-sm text-gray-600">{isActCollapsed ? '▶' : '▼'}</span>
                                  <h4 className="font-semibold text-indigo-700">
                                    {actKey === 'no_act' ? 'Unassigned Chapters' : actInfo?.title || `Act ${actNumber}`}
                                  </h4>
                                  <span className="ml-auto text-xs text-gray-600">
                                    {actChapters.length} chapter{actChapters.length !== 1 ? 's' : ''}
                                  </span>
                                </div>
                                {!isActCollapsed && (
                                  <>
                                    {actInfo?.description && (
                                      <p className="text-sm text-gray-600 mb-3 mt-2">{actInfo.description}</p>
                                    )}
                                    <div className="space-y-2 mt-2">
                                  {actChapters
                                    .sort((a, b) => (a.outline_chapter_number || 0) - (b.outline_chapter_number || 0))
                                    .map((chapter) => (
                                      <div
                                        key={chapter.id}
                                        className="bg-gray-50 p-3 rounded-lg border border-gray-200 hover:border-indigo-300 transition-colors"
                                      >
                                        <div className="flex justify-between items-start">
                                          <Link
                                            to={`/projects/${id}/chapters/${chapter.id}`}
                                            className="flex-1"
                                          >
                                            <div className="flex items-baseline gap-2">
                                              {chapter.outline_chapter_number !== null && (
                                                <span className="text-xs font-semibold text-indigo-600">
                                                  Ch. {chapter.outline_chapter_number}
                                                </span>
                                              )}
                                              <h5 className="font-medium text-gray-900 hover:text-indigo-600">
                                                {chapter.title}
                                              </h5>
                                            </div>
                                            {chapter.summary && (
                                              <p className="text-sm text-gray-600 mt-1">{chapter.summary}</p>
                                            )}
                                            <div className="flex items-center gap-3 mt-2">
                                              <span className="text-xs text-gray-500">{chapter.word_count} words</span>
                                            </div>
                                          </Link>
                                          <button
                                            onClick={() => {
                                              if (window.confirm(`Are you sure you want to delete "${chapter.title}"?`)) {
                                                deleteChapter(chapter.id);
                                              }
                                            }}
                                            className="ml-4 text-red-600 hover:text-red-800 text-sm font-medium"
                                          >
                                            Delete
                                          </button>
                                        </div>
                                      </div>
                                    ))}
                                    </div>
                                  </>
                                )}
                              </div>
                            );
                          })}
                      </div>
                    )}
                  </div>
                  )}
                </div>
                );
              });
            })()}

            {chapters.length === 0 && (
              <div className="bg-indigo-50 border-2 border-indigo-200 rounded-lg p-6 text-center">
                <div className="text-indigo-600 text-4xl mb-3">✍️</div>
                <h3 className="text-lg font-semibold text-gray-800 mb-2">Ready to Write!</h3>
                <p className="text-gray-600 mb-4">
                  Chapters are where you bring your story to life. Write the actual narrative content with all your world-building in place.
                </p>
                {worldStates.length === 0 || characters.length === 0 || quests.length === 0 || outlines.length === 0 ? (
                  <p className="text-sm text-amber-600 mb-4">
                    ⚠️ <strong>Recommended:</strong> Complete all previous steps first. You should have World States, Characters, Quests, and a Book Outline before writing chapters.
                  </p>
                ) : (
                  <p className="text-sm text-gray-500 mb-4">
                    💡 <strong>Tip:</strong> Everything is in place! You can now write chapters with full context of your world, characters, quests, and story structure.
                  </p>
                )}
                <button
                  onClick={handleCreateChapter}
                  className="bg-indigo-600 text-white px-6 py-3 rounded-lg hover:bg-indigo-700 font-medium"
                >
                  Write Your First Chapter
                </button>
              </div>
            )}
          </div>
        </div>
      )}

      {activeTab === 'characters' && (
        <div>
          <div className="flex justify-between items-center mb-4">
            <h2 className="text-2xl font-bold">Characters</h2>
            <button
              onClick={handleCreateCharacter}
              className="bg-indigo-600 text-white px-4 py-2 rounded hover:bg-indigo-700"
            >
              Add Character
            </button>
          </div>
          <div className="grid md:grid-cols-2 lg:grid-cols-3 gap-4">
            {characters.map((character) => (
              <div key={character.id} className="bg-white p-4 rounded-lg shadow">
                <div className="flex justify-between items-start">
                  <div className="flex-1">
                    <h3 className="font-bold text-lg">{character.name}</h3>
                    <p className="text-sm text-gray-600">{character.class_name} - Level {character.level}</p>
                    <div className="mt-2 text-xs text-gray-500">
                      <div>STR: {character.stats.strength} | INT: {character.stats.intelligence}</div>
                      <div>AGI: {character.stats.agility} | VIT: {character.stats.vitality}</div>
                    </div>
                  </div>
                  <div className="flex flex-col gap-2 ml-2">
                    <button
                      onClick={() => handleEditCharacter(character)}
                      className="text-indigo-600 hover:text-indigo-800 text-sm font-medium"
                    >
                      Edit
                    </button>
                    <button
                      onClick={() => handleDeleteCharacter(character.id, character.name)}
                      className="text-red-600 hover:text-red-800 text-sm font-medium"
                    >
                      Delete
                    </button>
                  </div>
                </div>
              </div>
            ))}
            {characters.length === 0 && (
              <div className="bg-purple-50 border-2 border-purple-200 rounded-lg p-6 text-center">
                <div className="text-purple-600 text-4xl mb-3">⚔️</div>
                <h3 className="text-lg font-semibold text-gray-800 mb-2">Build Your Cast</h3>
                <p className="text-gray-600 mb-4">
                  Characters are the heroes, villains, and NPCs that populate your world. Define their stats, skills, and progression.
                </p>
                {worldStates.length === 0 ? (
                  <p className="text-sm text-amber-600 mb-4">
                    ⚠️ <strong>Recommended:</strong> Create a World State first to define the game mechanics (stats, skills, classes) that your characters will use.
                  </p>
                ) : (
                  <p className="text-sm text-gray-500 mb-4">
                    💡 <strong>Tip:</strong> Your characters should align with the game rules you've established in your World State.
                  </p>
                )}
                <button
                  onClick={handleCreateCharacter}
                  className="bg-indigo-600 text-white px-6 py-3 rounded-lg hover:bg-indigo-700 font-medium"
                >
                  Create Your First Character
                </button>
              </div>
            )}
          </div>
        </div>
      )}

      {activeTab === 'quests' && (
        <div>
          <div className="flex justify-between items-center mb-4">
            <h2 className="text-2xl font-bold">Quests</h2>
            <button
              onClick={handleCreateQuest}
              className="bg-indigo-600 text-white px-4 py-2 rounded hover:bg-indigo-700"
            >
              Add Quest
            </button>
          </div>
          <div className="space-y-4">
            {quests.map((quest) => (
              <div key={quest.id} className="bg-white p-4 rounded-lg shadow">
                <div className="flex justify-between items-start">
                  <div className="flex-1">
                    <h3 className="font-bold text-lg">{quest.title}</h3>
                    <p className="text-sm text-gray-600 mt-1">{quest.description}</p>
                  </div>
                  <div className="flex items-center gap-3 ml-4">
                    <span className={`px-3 py-1 rounded text-xs font-medium ${
                      quest.status === 'completed' ? 'bg-green-100 text-green-800' :
                      quest.status === 'in_progress' ? 'bg-blue-100 text-blue-800' :
                      'bg-gray-100 text-gray-800'
                    }`}>
                      {quest.status.replace('_', ' ')}
                    </span>
                    <button
                      onClick={() => handleEditQuest(quest)}
                      className="text-indigo-600 hover:text-indigo-800 text-sm font-medium"
                    >
                      Edit
                    </button>
                    <button
                      onClick={() => handleDeleteQuest(quest.id, quest.title)}
                      className="text-red-600 hover:text-red-800 text-sm font-medium"
                    >
                      Delete
                    </button>
                  </div>
                </div>
              </div>
            ))}
            {quests.length === 0 && (
              <div className="bg-amber-50 border-2 border-amber-200 rounded-lg p-6 text-center">
                <div className="text-amber-600 text-4xl mb-3">📜</div>
                <h3 className="text-lg font-semibold text-gray-800 mb-2">Design Your Quests</h3>
                <p className="text-gray-600 mb-4">
                  Quests drive the narrative forward with objectives, rewards, and progression. Create main storylines and side quests.
                </p>
                {worldStates.length === 0 || characters.length === 0 ? (
                  <p className="text-sm text-amber-600 mb-4">
                    ⚠️ <strong>Recommended:</strong> Create World States and Characters first. Quests work best when you have a world and characters to interact with them.
                  </p>
                ) : (
                  <p className="text-sm text-gray-500 mb-4">
                    💡 <strong>Tip:</strong> Design quests that showcase your characters' abilities and fit within your world's lore.
                  </p>
                )}
                <button
                  onClick={handleCreateQuest}
                  className="bg-indigo-600 text-white px-6 py-3 rounded-lg hover:bg-indigo-700 font-medium"
                >
                  Create Your First Quest
                </button>
              </div>
            )}
          </div>
        </div>
      )}

      {activeTab === 'world' && (
        <div>
          <div className="flex justify-between items-center mb-4">
            <h2 className="text-2xl font-bold">World States</h2>
            <button
              onClick={handleCreateWorldState}
              className="bg-indigo-600 text-white px-4 py-2 rounded hover:bg-indigo-700"
            >
              Add World State
            </button>
          </div>
          <div className="space-y-4">
            {worldStates.map((worldState) => (
              <div key={worldState.id} className="bg-white p-6 rounded-lg shadow">
                <h3 className="font-bold text-lg mb-2">{worldState.name}</h3>
                <p className="text-gray-600 mb-4">{worldState.description}</p>

                <div className="grid md:grid-cols-3 gap-4">
                  <div>
                    <h4 className="font-semibold text-sm text-gray-700 mb-2">Locations</h4>
                    {worldState.locations && worldState.locations.length > 0 ? (
                      <ul className="text-sm text-gray-600 space-y-1">
                        {worldState.locations.map((loc: any, idx: number) => (
                          <li key={idx}>• {typeof loc === 'string' ? loc : loc.name || 'Unnamed'}</li>
                        ))}
                      </ul>
                    ) : (
                      <p className="text-xs text-gray-400">No locations</p>
                    )}
                  </div>

                  <div>
                    <h4 className="font-semibold text-sm text-gray-700 mb-2">Factions</h4>
                    {worldState.factions && worldState.factions.length > 0 ? (
                      <ul className="text-sm text-gray-600 space-y-1">
                        {worldState.factions.map((faction: any, idx: number) => (
                          <li key={idx}>• {typeof faction === 'string' ? faction : faction.name || 'Unnamed'}</li>
                        ))}
                      </ul>
                    ) : (
                      <p className="text-xs text-gray-400">No factions</p>
                    )}
                  </div>

                  <div>
                    <h4 className="font-semibold text-sm text-gray-700 mb-2">Timeline</h4>
                    {worldState.timeline && worldState.timeline.length > 0 ? (
                      <ul className="text-sm text-gray-600 space-y-1">
                        {worldState.timeline.map((event: any, idx: number) => (
                          <li key={idx} className="text-xs">
                            {typeof event === 'string' ? event : `${event.date || ''}: ${event.event || 'Event'}`}
                          </li>
                        ))}
                      </ul>
                    ) : (
                      <p className="text-xs text-gray-400">No timeline events</p>
                    )}
                  </div>
                </div>
              </div>
            ))}
            {worldStates.length === 0 && (
              <div className="bg-blue-50 border-2 border-blue-200 rounded-lg p-6 text-center">
                <div className="text-blue-600 text-4xl mb-3">🌍</div>
                <h3 className="text-lg font-semibold text-gray-800 mb-2">Start Your Journey Here</h3>
                <p className="text-gray-600 mb-4">
                  World States define the foundation of your litRPG story - the game mechanics, magic systems, locations, and rules that govern your universe.
                </p>
                <p className="text-sm text-gray-500 mb-4">
                  💡 <strong>Tip:</strong> Create your world state first to establish the RPG rules. This helps ensure characters, quests, and chapters are consistent with your game mechanics.
                </p>
                <button
                  onClick={handleCreateWorldState}
                  className="bg-indigo-600 text-white px-6 py-3 rounded-lg hover:bg-indigo-700 font-medium"
                >
                  Create Your First World State
                </button>
              </div>
            )}
          </div>
        </div>
      )}

      {activeTab === 'outline' && (
        <div>
          <div className="flex justify-between items-center mb-4">
            <h2 className="text-2xl font-bold">Book Outline</h2>
            <button
              onClick={() => setShowOutlineModal(true)}
              className="bg-indigo-600 text-white px-4 py-2 rounded hover:bg-indigo-700"
            >
              Create Outline
            </button>
          </div>
          <div className="space-y-4">
            {outlines.map((outline) => {
              const isOutlineCollapsed = collapsedOutlines.has(`outline_tab_${outline.id}`);

              return (
              <div key={outline.id} className="bg-white rounded-lg shadow">
                <div className="flex justify-between items-start p-6 pb-4">
                  <div
                    className="flex-1 cursor-pointer hover:bg-gray-50 -m-6 p-6 rounded-t-lg transition-colors"
                    onClick={() => toggleOutline(`outline_tab_${outline.id}`)}
                  >
                    <div className="flex items-center gap-2 mb-2">
                      <span className="text-lg text-gray-600">{isOutlineCollapsed ? '▶' : '▼'}</span>
                      <h3 className="font-bold text-xl">{outline.title}</h3>
                    </div>
                    {!isOutlineCollapsed && <p className="text-gray-600 ml-7">{outline.description}</p>}
                  </div>
                  <div className="flex gap-2 ml-4 z-10">
                    <button
                      onClick={(e) => {
                        e.stopPropagation();
                        handleGenerateChaptersFromOutline(outline.id);
                      }}
                      className="px-3 py-1 bg-green-600 text-white text-sm rounded hover:bg-green-700"
                    >
                      Generate Chapters
                    </button>
                    <button
                      onClick={(e) => {
                        e.stopPropagation();
                        deleteOutline(outline.id);
                      }}
                      className="text-red-600 hover:text-red-800 text-sm"
                    >
                      Delete
                    </button>
                  </div>
                </div>

                {!isOutlineCollapsed && outline.structure && outline.structure.length > 0 && (
                  <div className="space-y-4 px-6 pb-4">
                    {outline.structure.map((act, actIdx) => {
                      const actCollapseKey = `outline_tab_${outline.id}_act_${actIdx}`;
                      const isActCollapsed = collapsedActs.has(actCollapseKey);

                      return (
                      <div key={actIdx} className="border-l-4 border-indigo-500 pl-4">
                        <div
                          className="flex items-center gap-2 cursor-pointer hover:bg-indigo-50 -ml-4 pl-4 py-1 rounded transition-colors"
                          onClick={() => toggleAct(actCollapseKey)}
                        >
                          <span className="text-sm text-gray-600">{isActCollapsed ? '▶' : '▼'}</span>
                          <h4 className="font-semibold text-lg text-indigo-700">{act.title}</h4>
                          {act.chapters && (
                            <span className="ml-auto text-xs text-gray-600">
                              {act.chapters.length} chapter{act.chapters.length !== 1 ? 's' : ''}
                            </span>
                          )}
                        </div>
                        {!isActCollapsed && (
                          <>
                            {act.description && <p className="text-sm text-gray-600 mt-1">{act.description}</p>}

                            {act.chapters && act.chapters.length > 0 && (
                              <div className="mt-3 space-y-2">
                                {act.chapters.map((chapter, chIdx) => (
                                  <div key={chIdx} className="bg-gray-50 p-3 rounded">
                                    <div className="font-medium">
                                      Chapter {chapter.number}: {chapter.title}
                                    </div>
                                    <p className="text-sm text-gray-700 mt-1">{chapter.summary}</p>
                                    {chapter.related_quests && chapter.related_quests.length > 0 && (
                                      <div className="text-xs text-indigo-600 mt-2">
                                        Quests: {chapter.related_quests.join(', ')}
                                      </div>
                                    )}
                                  </div>
                                ))}
                              </div>
                            )}
                          </>
                        )}
                      </div>
                      )
                    })}
                  </div>
                )}

                {outline.notes && (
                  <div className="mt-4 p-3 bg-yellow-50 rounded border border-yellow-200">
                    <h5 className="font-semibold text-sm text-yellow-900">Notes:</h5>
                    <p className="text-sm text-yellow-800 mt-1">{outline.notes}</p>
                  </div>
                )}
              </div>
            );
            })}
            {outlines.length === 0 && (
              <div className="bg-green-50 border-2 border-green-200 rounded-lg p-6 text-center">
                <div className="text-green-600 text-4xl mb-3">📚</div>
                <h3 className="text-lg font-semibold text-gray-800 mb-2">Structure Your Story</h3>
                <p className="text-gray-600 mb-4">
                  Book Outlines organize your narrative into acts, arcs, and chapters. Plan the flow of your story and character development.
                </p>
                {worldStates.length === 0 || characters.length === 0 || quests.length === 0 ? (
                  <p className="text-sm text-amber-600 mb-4">
                    ⚠️ <strong>Recommended:</strong> Create World States, Characters, and Quests first. Your outline will reference these elements to plan how they evolve throughout the story.
                  </p>
                ) : (
                  <p className="text-sm text-gray-500 mb-4">
                    💡 <strong>Tip:</strong> Now that you have your world, characters, and quests defined, you can plan how they all come together in your narrative.
                  </p>
                )}
                <button
                  onClick={() => setShowOutlineModal(true)}
                  className="bg-indigo-600 text-white px-6 py-3 rounded-lg hover:bg-indigo-700 font-medium"
                >
                  Create Your Book Outline
                </button>
              </div>
            )}
          </div>
        </div>
      )}

      {activeTab === 'ai' && (
        <div>
          <h2 className="text-2xl font-bold mb-4">AI Assistant</h2>
          <div className="bg-white p-6 rounded-lg shadow">
            <div className="space-y-4">
              <div>
                <label className="block text-gray-700 font-medium mb-2">
                  Ask the AI Assistant
                </label>
                <textarea
                  value={aiMessage}
                  onChange={(e) => setAiMessage(e.target.value)}
                  className="w-full px-4 py-2 border border-gray-300 rounded-lg"
                  rows={4}
                  placeholder="e.g., Generate character stats for a level 5 mage"
                />
              </div>
              <button
                onClick={handleAiChat}
                disabled={aiLoading}
                className="bg-indigo-600 text-white px-6 py-2 rounded-lg hover:bg-indigo-700 disabled:opacity-50"
              >
                {aiLoading ? 'Thinking...' : 'Ask AI'}
              </button>
              {aiResponse && (
                <div className="mt-4 p-4 bg-gray-50 rounded-lg border border-gray-200">
                  <h3 className="font-bold mb-2">AI Response:</h3>
                  <p className="whitespace-pre-wrap">{aiResponse}</p>
                </div>
              )}
            </div>
          </div>
        </div>
      )}

      {/* World State Creation Modal */}
      {showWorldStateModal && (
        <div className="fixed inset-0 bg-black bg-opacity-50 flex items-center justify-center z-50 p-4">
          <div className="bg-white rounded-lg max-w-4xl w-full max-h-[90vh] overflow-y-auto">
            <div className="p-6">
              <div className="flex justify-between items-center mb-6">
                <h2 className="text-2xl font-bold">Create World State</h2>
                <button
                  onClick={() => setShowWorldStateModal(false)}
                  className="text-gray-500 hover:text-gray-700 text-2xl"
                >
                  ×
                </button>
              </div>

              {/* Mode Toggle */}
              <div className="flex space-x-4 mb-6 border-b">
                <button
                  onClick={() => setWorldStateMode('manual')}
                  className={`pb-2 px-4 font-medium ${
                    worldStateMode === 'manual'
                      ? 'border-b-2 border-indigo-600 text-indigo-600'
                      : 'text-gray-500 hover:text-gray-700'
                  }`}
                >
                  Manual Entry
                </button>
                <button
                  onClick={() => setWorldStateMode('ai')}
                  className={`pb-2 px-4 font-medium ${
                    worldStateMode === 'ai'
                      ? 'border-b-2 border-indigo-600 text-indigo-600'
                      : 'text-gray-500 hover:text-gray-700'
                  }`}
                >
                  AI Generate
                </button>
              </div>

              {/* Manual Entry Form */}
              {worldStateMode === 'manual' && (
                <div className="space-y-6">
                  <div>
                    <label className="block text-sm font-medium text-gray-700 mb-2">Name *</label>
                    <input
                      type="text"
                      value={worldStateForm.name}
                      onChange={(e) => setWorldStateForm({ ...worldStateForm, name: e.target.value })}
                      className="w-full px-3 py-2 border border-gray-300 rounded-lg"
                      placeholder="e.g., The Kingdom of Eldoria"
                    />
                  </div>

                  <div>
                    <label className="block text-sm font-medium text-gray-700 mb-2">Description</label>
                    <textarea
                      value={worldStateForm.description}
                      onChange={(e) => setWorldStateForm({ ...worldStateForm, description: e.target.value })}
                      className="w-full px-3 py-2 border border-gray-300 rounded-lg"
                      rows={3}
                      placeholder="Describe the overall world setting..."
                    />
                  </div>

                  {/* Locations */}
                  <div>
                    <div className="flex justify-between items-center mb-2">
                      <label className="block text-sm font-medium text-gray-700">Locations</label>
                      <button onClick={addLocation} className="text-sm text-indigo-600 hover:text-indigo-800">
                        + Add Location
                      </button>
                    </div>
                    {worldStateForm.locations.map((loc, idx) => (
                      <div key={idx} className="grid grid-cols-3 gap-2 mb-2">
                        <input
                          type="text"
                          value={loc.name}
                          onChange={(e) => {
                            const newLocs = [...worldStateForm.locations];
                            newLocs[idx].name = e.target.value;
                            setWorldStateForm({ ...worldStateForm, locations: newLocs });
                          }}
                          className="px-3 py-2 border border-gray-300 rounded-lg text-sm"
                          placeholder="Name"
                        />
                        <input
                          type="text"
                          value={loc.type}
                          onChange={(e) => {
                            const newLocs = [...worldStateForm.locations];
                            newLocs[idx].type = e.target.value;
                            setWorldStateForm({ ...worldStateForm, locations: newLocs });
                          }}
                          className="px-3 py-2 border border-gray-300 rounded-lg text-sm"
                          placeholder="Type (city, dungeon...)"
                        />
                        <input
                          type="text"
                          value={loc.description}
                          onChange={(e) => {
                            const newLocs = [...worldStateForm.locations];
                            newLocs[idx].description = e.target.value;
                            setWorldStateForm({ ...worldStateForm, locations: newLocs });
                          }}
                          className="px-3 py-2 border border-gray-300 rounded-lg text-sm"
                          placeholder="Description"
                        />
                      </div>
                    ))}
                  </div>

                  {/* Factions */}
                  <div>
                    <div className="flex justify-between items-center mb-2">
                      <label className="block text-sm font-medium text-gray-700">Factions</label>
                      <button onClick={addFaction} className="text-sm text-indigo-600 hover:text-indigo-800">
                        + Add Faction
                      </button>
                    </div>
                    {worldStateForm.factions.map((fac, idx) => (
                      <div key={idx} className="grid grid-cols-3 gap-2 mb-2">
                        <input
                          type="text"
                          value={fac.name}
                          onChange={(e) => {
                            const newFacs = [...worldStateForm.factions];
                            newFacs[idx].name = e.target.value;
                            setWorldStateForm({ ...worldStateForm, factions: newFacs });
                          }}
                          className="px-3 py-2 border border-gray-300 rounded-lg text-sm"
                          placeholder="Name"
                        />
                        <input
                          type="text"
                          value={fac.alignment}
                          onChange={(e) => {
                            const newFacs = [...worldStateForm.factions];
                            newFacs[idx].alignment = e.target.value;
                            setWorldStateForm({ ...worldStateForm, factions: newFacs });
                          }}
                          className="px-3 py-2 border border-gray-300 rounded-lg text-sm"
                          placeholder="Alignment"
                        />
                        <input
                          type="text"
                          value={fac.description}
                          onChange={(e) => {
                            const newFacs = [...worldStateForm.factions];
                            newFacs[idx].description = e.target.value;
                            setWorldStateForm({ ...worldStateForm, factions: newFacs });
                          }}
                          className="px-3 py-2 border border-gray-300 rounded-lg text-sm"
                          placeholder="Description"
                        />
                      </div>
                    ))}
                  </div>

                  {/* Timeline */}
                  <div>
                    <div className="flex justify-between items-center mb-2">
                      <label className="block text-sm font-medium text-gray-700">Timeline</label>
                      <button onClick={addTimelineEvent} className="text-sm text-indigo-600 hover:text-indigo-800">
                        + Add Event
                      </button>
                    </div>
                    {worldStateForm.timeline.map((evt, idx) => (
                      <div key={idx} className="grid grid-cols-3 gap-2 mb-2">
                        <input
                          type="text"
                          value={evt.date}
                          onChange={(e) => {
                            const newTimeline = [...worldStateForm.timeline];
                            newTimeline[idx].date = e.target.value;
                            setWorldStateForm({ ...worldStateForm, timeline: newTimeline });
                          }}
                          className="px-3 py-2 border border-gray-300 rounded-lg text-sm"
                          placeholder="Date"
                        />
                        <input
                          type="text"
                          value={evt.event}
                          onChange={(e) => {
                            const newTimeline = [...worldStateForm.timeline];
                            newTimeline[idx].event = e.target.value;
                            setWorldStateForm({ ...worldStateForm, timeline: newTimeline });
                          }}
                          className="px-3 py-2 border border-gray-300 rounded-lg text-sm"
                          placeholder="Event"
                        />
                        <input
                          type="text"
                          value={evt.description}
                          onChange={(e) => {
                            const newTimeline = [...worldStateForm.timeline];
                            newTimeline[idx].description = e.target.value;
                            setWorldStateForm({ ...worldStateForm, timeline: newTimeline });
                          }}
                          className="px-3 py-2 border border-gray-300 rounded-lg text-sm"
                          placeholder="Description"
                        />
                      </div>
                    ))}
                  </div>

                  <div className="flex justify-end space-x-4 pt-4">
                    <button
                      onClick={() => setShowWorldStateModal(false)}
                      className="px-6 py-2 border border-gray-300 rounded-lg hover:bg-gray-50"
                    >
                      Cancel
                    </button>
                    <button
                      onClick={handleManualSubmit}
                      disabled={!worldStateForm.name}
                      className="px-6 py-2 bg-indigo-600 text-white rounded-lg hover:bg-indigo-700 disabled:opacity-50"
                    >
                      Create World State
                    </button>
                  </div>
                </div>
              )}

              {/* AI Generate Form */}
              {worldStateMode === 'ai' && (
                <div className="space-y-6">
                  <div>
                    <label className="block text-sm font-medium text-gray-700 mb-2">
                      Describe the world you want to create
                    </label>
                    <textarea
                      value={aiWorldPrompt}
                      onChange={(e) => setAiWorldPrompt(e.target.value)}
                      className="w-full px-3 py-2 border border-gray-300 rounded-lg"
                      rows={6}
                      placeholder="Example: A high-fantasy medieval kingdom with 5 major cities, 3 warring factions, crystal-based magic system, and a 300-year timeline including founding, great wars, and current political tensions..."
                    />
                  </div>

                  <div className="bg-blue-50 p-4 rounded-lg">
                    <h4 className="font-medium text-blue-900 mb-2">Tips for AI Generation:</h4>
                    <ul className="text-sm text-blue-800 space-y-1 list-disc list-inside">
                      <li>Specify the genre (fantasy, sci-fi, post-apocalyptic, etc.)</li>
                      <li>Mention how many locations, factions, and timeline events you want</li>
                      <li>Include unique features (magic system, technology level, politics)</li>
                      <li>The more detailed your prompt, the better the results!</li>
                    </ul>
                  </div>

                  <div className="flex justify-end space-x-4 pt-4">
                    <button
                      onClick={() => setShowWorldStateModal(false)}
                      className="px-6 py-2 border border-gray-300 rounded-lg hover:bg-gray-50"
                    >
                      Cancel
                    </button>
                    <button
                      onClick={handleAiGenerate}
                      disabled={!aiWorldPrompt.trim() || aiWorldLoading}
                      className="px-6 py-2 bg-indigo-600 text-white rounded-lg hover:bg-indigo-700 disabled:opacity-50"
                    >
                      {aiWorldLoading ? 'Generating...' : 'Generate with AI'}
                    </button>
                  </div>
                </div>
              )}
            </div>
          </div>
        </div>
      )}

      {/* Chapter Creation Modal */}
      {showChapterModal && (
        <div className="fixed inset-0 bg-black bg-opacity-50 flex items-center justify-center z-50 p-4">
          <div className="bg-white rounded-lg max-w-2xl w-full max-h-[90vh] overflow-y-auto">
            <div className="p-6">
              <div className="flex justify-between items-center mb-6">
                <h2 className="text-2xl font-bold">Create Chapter</h2>
                <button
                  onClick={() => setShowChapterModal(false)}
                  className="text-gray-500 hover:text-gray-700 text-2xl"
                >
                  ×
                </button>
              </div>

              <div className="space-y-4">
                {/* Title */}
                <div>
                  <label className="block text-sm font-medium text-gray-700 mb-1">
                    Chapter Title *
                  </label>
                  <input
                    type="text"
                    value={chapterForm.title}
                    onChange={(e) => setChapterForm({ ...chapterForm, title: e.target.value })}
                    className="w-full px-3 py-2 border border-gray-300 rounded-md focus:ring-indigo-500 focus:border-indigo-500"
                    placeholder="Enter chapter title"
                  />
                </div>

                {/* Summary (optional) */}
                <div>
                  <label className="block text-sm font-medium text-gray-700 mb-1">
                    Summary (Optional)
                  </label>
                  <textarea
                    value={chapterForm.summary}
                    onChange={(e) => setChapterForm({ ...chapterForm, summary: e.target.value })}
                    className="w-full px-3 py-2 border border-gray-300 rounded-md focus:ring-indigo-500 focus:border-indigo-500"
                    rows={3}
                    placeholder="Brief summary of this chapter"
                  />
                </div>

                {/* Insert Position */}
                <div>
                  <label className="block text-sm font-medium text-gray-700 mb-1">
                    Insert Position
                  </label>
                  <select
                    value={chapterForm.insertPosition}
                    onChange={(e) => setChapterForm({
                      ...chapterForm,
                      insertPosition: e.target.value as 'beginning' | 'end' | 'after',
                      insertAfterChapterId: e.target.value === 'after' ? chapterForm.insertAfterChapterId : null
                    })}
                    className="w-full px-3 py-2 border border-gray-300 rounded-md focus:ring-indigo-500 focus:border-indigo-500"
                  >
                    <option value="end">At the end</option>
                    <option value="beginning">At the beginning</option>
                    {chapters.length > 0 && <option value="after">After a specific chapter</option>}
                  </select>
                </div>

                {/* After Chapter Selection (only if 'after' is selected) */}
                {chapterForm.insertPosition === 'after' && (
                  <div>
                    <label className="block text-sm font-medium text-gray-700 mb-1">
                      After Chapter
                    </label>
                    <select
                      value={chapterForm.insertAfterChapterId || ''}
                      onChange={(e: React.ChangeEvent<HTMLSelectElement>) => setChapterForm({
                        ...chapterForm,
                        insertAfterChapterId: e.target.value || null
                      })}
                      className="w-full px-3 py-2 border border-gray-300 rounded-md focus:ring-indigo-500 focus:border-indigo-500"
                    >
                      <option value="">Select a chapter</option>
                      {chapters
                        .filter((chapter: any) => {
                          // If an outline is selected, only show chapters from that outline
                          // If no outline (manual chapter), show all chapters
                          if (chapterForm.outline_id) {
                            return chapter.outline_id === chapterForm.outline_id;
                          }
                          return true;
                        })
                        .map((chapter: any) => (
                          <option key={chapter.id} value={chapter.id}>
                            {chapter.title}
                          </option>
                        ))}
                    </select>
                  </div>
                )}

                {/* Outline Selection */}
                <div>
                  <label className="block text-sm font-medium text-gray-700 mb-1">
                    Link to Outline (Optional)
                  </label>
                  <select
                    value={chapterForm.outline_id || ''}
                    onChange={(e) => {
                      const outlineId = e.target.value || null;
                      setChapterForm({
                        ...chapterForm,
                        outline_id: outlineId,
                        act_number: null,
                        outline_chapter_number: null,
                      });
                    }}
                    className="w-full px-3 py-2 border border-gray-300 rounded-md focus:ring-indigo-500 focus:border-indigo-500"
                  >
                    <option value="">None (Manual Chapter)</option>
                    {outlines.map((outline) => (
                      <option key={outline.id} value={outline.id}>
                        {outline.title}
                      </option>
                    ))}
                  </select>
                </div>

                {/* Act and Chapter Number Selection (only if outline selected) */}
                {chapterForm.outline_id && (() => {
                  const selectedOutline = outlines.find(o => o.id === chapterForm.outline_id);
                  if (!selectedOutline) return null;

                  const acts = selectedOutline.structure.filter((s: any) => s.type === 'act');

                  return (
                    <>
                      <div>
                        <label className="block text-sm font-medium text-gray-700 mb-1">
                          Act *
                        </label>
                        <select
                          value={chapterForm.act_number || ''}
                          onChange={(e) => {
                            const actNum = e.target.value ? parseInt(e.target.value) : null;
                            setChapterForm({
                              ...chapterForm,
                              act_number: actNum,
                              outline_chapter_number: null,
                            });
                          }}
                          className="w-full px-3 py-2 border border-gray-300 rounded-md focus:ring-indigo-500 focus:border-indigo-500"
                        >
                          <option value="">Select an act</option>
                          {acts.map((act: any, idx: number) => (
                            <option key={idx} value={idx + 1}>
                              {act.title}
                            </option>
                          ))}
                        </select>
                      </div>

                      {chapterForm.act_number !== null && (() => {
                        const selectedAct = acts[chapterForm.act_number - 1];
                        if (!selectedAct || !selectedAct.chapters) return null;

                        return (
                          <div>
                            <label className="block text-sm font-medium text-gray-700 mb-1">
                              Chapter in Act *
                            </label>
                            <select
                              value={chapterForm.outline_chapter_number || ''}
                              onChange={(e) => {
                                const chNum = e.target.value ? parseInt(e.target.value) : null;
                                setChapterForm({
                                  ...chapterForm,
                                  outline_chapter_number: chNum,
                                });
                              }}
                              className="w-full px-3 py-2 border border-gray-300 rounded-md focus:ring-indigo-500 focus:border-indigo-500"
                            >
                              <option value="">Select a chapter</option>
                              {selectedAct.chapters.map((ch: any) => (
                                <option key={ch.number} value={ch.number}>
                                  Chapter {ch.number}: {ch.title}
                                </option>
                              ))}
                            </select>
                          </div>
                        );
                      })()}
                    </>
                  );
                })()}

                {/* Submit Button */}
                <div className="flex justify-end gap-3 pt-4">
                  <button
                    onClick={() => setShowChapterModal(false)}
                    className="px-4 py-2 text-gray-700 bg-gray-100 rounded-md hover:bg-gray-200"
                  >
                    Cancel
                  </button>
                  <button
                    onClick={handleChapterSubmit}
                    disabled={!chapterForm.title}
                    className="px-4 py-2 bg-indigo-600 text-white rounded-md hover:bg-indigo-700 disabled:opacity-50"
                  >
                    Create Chapter
                  </button>
                </div>
              </div>
            </div>
          </div>
        </div>
      )}

      {/* Character Creation Modal */}
      {showCharacterModal && (
        <div className="fixed inset-0 bg-black bg-opacity-50 flex items-center justify-center z-50 p-4">
          <div className="bg-white rounded-lg max-w-4xl w-full max-h-[90vh] overflow-y-auto">
            <div className="p-6">
              <div className="flex justify-between items-center mb-6">
                <h2 className="text-2xl font-bold">{editingCharacterId ? 'Edit Character' : 'Create Character'}</h2>
                <button
                  onClick={() => {
                    setShowCharacterModal(false);
                    setEditingCharacterId(null);
                  }}
                  className="text-gray-500 hover:text-gray-700 text-2xl"
                >
                  ×
                </button>
              </div>

              {/* Mode Toggle */}
              <div className="flex space-x-4 mb-6 border-b">
                <button
                  onClick={() => setCharacterMode('manual')}
                  className={`pb-2 px-4 font-medium ${
                    characterMode === 'manual'
                      ? 'border-b-2 border-indigo-600 text-indigo-600'
                      : 'text-gray-500 hover:text-gray-700'
                  }`}
                >
                  Manual Entry
                </button>
                <button
                  onClick={() => setCharacterMode('ai')}
                  className={`pb-2 px-4 font-medium ${
                    characterMode === 'ai'
                      ? 'border-b-2 border-indigo-600 text-indigo-600'
                      : 'text-gray-500 hover:text-gray-700'
                  }`}
                >
                  AI Generate
                </button>
              </div>

              {/* Manual Entry Form */}
              {characterMode === 'manual' && (
                <div className="space-y-6">
                  <div className="grid grid-cols-2 gap-4">
                    <div>
                      <label className="block text-sm font-medium text-gray-700 mb-2">Name *</label>
                      <input
                        type="text"
                        value={characterForm.name}
                        onChange={(e) => setCharacterForm({ ...characterForm, name: e.target.value })}
                        className="w-full px-3 py-2 border border-gray-300 rounded-lg"
                        placeholder="e.g., Aria Stormborn"
                      />
                    </div>
                    <div>
                      <label className="block text-sm font-medium text-gray-700 mb-2">Class</label>
                      <input
                        type="text"
                        value={characterForm.class_name}
                        onChange={(e) => setCharacterForm({ ...characterForm, class_name: e.target.value })}
                        className="w-full px-3 py-2 border border-gray-300 rounded-lg"
                        placeholder="e.g., Mage, Warrior, Rogue"
                      />
                    </div>
                  </div>

                  <div>
                    <label className="block text-sm font-medium text-gray-700 mb-2">Level</label>
                    <input
                      type="number"
                      min="1"
                      value={characterForm.level}
                      onChange={(e) => setCharacterForm({ ...characterForm, level: parseInt(e.target.value) || 1 })}
                      className="w-full px-3 py-2 border border-gray-300 rounded-lg"
                    />
                  </div>

                  <div>
                    <label className="block text-sm font-medium text-gray-700 mb-2">Description</label>
                    <textarea
                      value={characterForm.description}
                      onChange={(e) => setCharacterForm({ ...characterForm, description: e.target.value })}
                      className="w-full px-3 py-2 border border-gray-300 rounded-lg"
                      rows={3}
                      placeholder="Character background and appearance..."
                    />
                  </div>

                  {/* Stats */}
                  <div>
                    <label className="block text-sm font-medium text-gray-700 mb-2">Stats</label>
                    <div className="grid grid-cols-4 gap-3">
                      <div>
                        <label className="text-xs text-gray-600">STR</label>
                        <input
                          type="number"
                          value={characterForm.stats.strength}
                          onChange={(e) => setCharacterForm({
                            ...characterForm,
                            stats: { ...characterForm.stats, strength: parseInt(e.target.value) || 0 }
                          })}
                          className="w-full px-2 py-1 border border-gray-300 rounded text-sm"
                        />
                      </div>
                      <div>
                        <label className="text-xs text-gray-600">INT</label>
                        <input
                          type="number"
                          value={characterForm.stats.intelligence}
                          onChange={(e) => setCharacterForm({
                            ...characterForm,
                            stats: { ...characterForm.stats, intelligence: parseInt(e.target.value) || 0 }
                          })}
                          className="w-full px-2 py-1 border border-gray-300 rounded text-sm"
                        />
                      </div>
                      <div>
                        <label className="text-xs text-gray-600">AGI</label>
                        <input
                          type="number"
                          value={characterForm.stats.agility}
                          onChange={(e) => setCharacterForm({
                            ...characterForm,
                            stats: { ...characterForm.stats, agility: parseInt(e.target.value) || 0 }
                          })}
                          className="w-full px-2 py-1 border border-gray-300 rounded text-sm"
                        />
                      </div>
                      <div>
                        <label className="text-xs text-gray-600">VIT</label>
                        <input
                          type="number"
                          value={characterForm.stats.vitality}
                          onChange={(e) => setCharacterForm({
                            ...characterForm,
                            stats: { ...characterForm.stats, vitality: parseInt(e.target.value) || 0 }
                          })}
                          className="w-full px-2 py-1 border border-gray-300 rounded text-sm"
                        />
                      </div>
                    </div>
                  </div>

                  {/* Skills */}
                  <div>
                    <div className="flex justify-between items-center mb-2">
                      <label className="block text-sm font-medium text-gray-700">Skills</label>
                      <button onClick={addSkill} className="text-sm text-indigo-600 hover:text-indigo-800">
                        + Add Skill
                      </button>
                    </div>
                    {characterForm.skills.map((skill, idx) => (
                      <div key={idx} className="grid grid-cols-3 gap-2 mb-2">
                        <input
                          type="text"
                          value={skill.name}
                          onChange={(e) => {
                            const newSkills = [...characterForm.skills];
                            newSkills[idx].name = e.target.value;
                            setCharacterForm({ ...characterForm, skills: newSkills });
                          }}
                          className="px-3 py-2 border border-gray-300 rounded-lg text-sm"
                          placeholder="Skill name"
                        />
                        <input
                          type="number"
                          value={skill.level}
                          onChange={(e) => {
                            const newSkills = [...characterForm.skills];
                            newSkills[idx].level = parseInt(e.target.value) || 1;
                            setCharacterForm({ ...characterForm, skills: newSkills });
                          }}
                          className="px-3 py-2 border border-gray-300 rounded-lg text-sm"
                          placeholder="Level"
                          min="1"
                        />
                        <input
                          type="number"
                          value={skill.mana_cost}
                          onChange={(e) => {
                            const newSkills = [...characterForm.skills];
                            newSkills[idx].mana_cost = parseInt(e.target.value) || 0;
                            setCharacterForm({ ...characterForm, skills: newSkills });
                          }}
                          className="px-3 py-2 border border-gray-300 rounded-lg text-sm"
                          placeholder="Mana cost"
                          min="0"
                        />
                      </div>
                    ))}
                  </div>

                  {/* Inventory */}
                  <div>
                    <div className="flex justify-between items-center mb-2">
                      <label className="block text-sm font-medium text-gray-700">Inventory</label>
                      <button onClick={addInventoryItem} className="text-sm text-indigo-600 hover:text-indigo-800">
                        + Add Item
                      </button>
                    </div>
                    {characterForm.inventory.map((item, idx) => (
                      <div key={idx} className="grid grid-cols-3 gap-2 mb-2">
                        <input
                          type="text"
                          value={item.item}
                          onChange={(e) => {
                            const newInventory = [...characterForm.inventory];
                            newInventory[idx].item = e.target.value;
                            setCharacterForm({ ...characterForm, inventory: newInventory });
                          }}
                          className="px-3 py-2 border border-gray-300 rounded-lg text-sm"
                          placeholder="Item name"
                        />
                        <input
                          type="number"
                          value={item.quantity}
                          onChange={(e) => {
                            const newInventory = [...characterForm.inventory];
                            newInventory[idx].quantity = parseInt(e.target.value) || 1;
                            setCharacterForm({ ...characterForm, inventory: newInventory });
                          }}
                          className="px-3 py-2 border border-gray-300 rounded-lg text-sm"
                          placeholder="Quantity"
                          min="1"
                        />
                        <input
                          type="text"
                          value={item.rarity}
                          onChange={(e) => {
                            const newInventory = [...characterForm.inventory];
                            newInventory[idx].rarity = e.target.value;
                            setCharacterForm({ ...characterForm, inventory: newInventory });
                          }}
                          className="px-3 py-2 border border-gray-300 rounded-lg text-sm"
                          placeholder="Rarity"
                        />
                      </div>
                    ))}
                  </div>

                  {/* Personality */}
                  <div>
                    <label className="block text-sm font-medium text-gray-700 mb-2">Personality Traits</label>
                    <textarea
                      value={characterForm.personality_traits}
                      onChange={(e) => setCharacterForm({ ...characterForm, personality_traits: e.target.value })}
                      className="w-full px-3 py-2 border border-gray-300 rounded-lg"
                      rows={2}
                      placeholder="e.g., Brave, cunning, hot-tempered..."
                    />
                  </div>

                  <div className="flex justify-end space-x-4 pt-4">
                    <button
                      onClick={() => setShowCharacterModal(false)}
                      className="px-6 py-2 border border-gray-300 rounded-lg hover:bg-gray-50"
                    >
                      Cancel
                    </button>
                    <button
                      onClick={handleManualCharacterSubmit}
                      disabled={!characterForm.name}
                      className="px-6 py-2 bg-indigo-600 text-white rounded-lg hover:bg-indigo-700 disabled:opacity-50"
                    >
                      {editingCharacterId ? 'Update Character' : 'Create Character'}
                    </button>
                  </div>
                </div>
              )}

              {/* AI Generate Form */}
              {characterMode === 'ai' && (
                <div className="space-y-6">
                  <div>
                    <label className="block text-sm font-medium text-gray-700 mb-2">
                      Describe the character you want to create
                    </label>
                    <textarea
                      value={aiCharacterPrompt}
                      onChange={(e) => setAiCharacterPrompt(e.target.value)}
                      className="w-full px-3 py-2 border border-gray-300 rounded-lg"
                      rows={6}
                      placeholder="Example: A level 15 fire mage named Pyra with high intelligence and fire-based skills. She wields a legendary staff and has a fiery personality. Include 3-4 fire spells and some magical items in her inventory..."
                    />
                  </div>

                  <div className="bg-blue-50 p-4 rounded-lg">
                    <h4 className="font-medium text-blue-900 mb-2">Tips for AI Generation:</h4>
                    <ul className="text-sm text-blue-800 space-y-1 list-disc list-inside">
                      <li>Specify the character's name, class, and level</li>
                      <li>Mention their primary attributes and combat style</li>
                      <li>Include personality traits and background</li>
                      <li>List specific skills or equipment you want them to have</li>
                      <li>The more detailed your prompt, the better the results!</li>
                    </ul>
                  </div>

                  <div className="flex justify-end space-x-4 pt-4">
                    <button
                      onClick={() => setShowCharacterModal(false)}
                      className="px-6 py-2 border border-gray-300 rounded-lg hover:bg-gray-50"
                    >
                      Cancel
                    </button>
                    <button
                      onClick={handleAiCharacterGenerate}
                      disabled={!aiCharacterPrompt.trim() || aiCharacterLoading}
                      className="px-6 py-2 bg-indigo-600 text-white rounded-lg hover:bg-indigo-700 disabled:opacity-50"
                    >
                      {aiCharacterLoading ? 'Generating...' : 'Generate with AI'}
                    </button>
                  </div>
                </div>
              )}
            </div>
          </div>
        </div>
      )}

      {/* Quest Creation Modal */}
      {showQuestModal && (
        <div className="fixed inset-0 bg-black bg-opacity-50 flex items-center justify-center z-50 p-4">
          <div className="bg-white rounded-lg max-w-4xl w-full max-h-[90vh] overflow-y-auto">
            <div className="p-6">
              <div className="flex justify-between items-center mb-6">
                <h2 className="text-2xl font-bold">{editingQuestId ? 'Edit Quest' : 'Create Quest'}</h2>
                <button
                  onClick={() => {
                    setShowQuestModal(false);
                    setEditingQuestId(null);
                  }}
                  className="text-gray-500 hover:text-gray-700 text-2xl"
                >
                  ×
                </button>
              </div>

              {/* Mode Toggle */}
              <div className="flex space-x-4 mb-6 border-b">
                <button
                  onClick={() => setQuestMode('manual')}
                  className={`pb-2 px-4 font-medium ${
                    questMode === 'manual'
                      ? 'border-b-2 border-indigo-600 text-indigo-600'
                      : 'text-gray-500 hover:text-gray-700'
                  }`}
                >
                  Manual Entry
                </button>
                <button
                  onClick={() => setQuestMode('ai')}
                  className={`pb-2 px-4 font-medium ${
                    questMode === 'ai'
                      ? 'border-b-2 border-indigo-600 text-indigo-600'
                      : 'text-gray-500 hover:text-gray-700'
                  }`}
                >
                  AI Generate
                </button>
              </div>

              {/* Manual Entry Form */}
              {questMode === 'manual' && (
                <div className="space-y-6">
                  <div>
                    <label className="block text-sm font-medium text-gray-700 mb-2">Title *</label>
                    <input
                      type="text"
                      value={questForm.title}
                      onChange={(e) => setQuestForm({ ...questForm, title: e.target.value })}
                      className="w-full px-3 py-2 border border-gray-300 rounded-lg"
                      placeholder="e.g., Slay the Dragon of Mount Doom"
                    />
                  </div>

                  <div>
                    <label className="block text-sm font-medium text-gray-700 mb-2">Description</label>
                    <textarea
                      value={questForm.description}
                      onChange={(e) => setQuestForm({ ...questForm, description: e.target.value })}
                      className="w-full px-3 py-2 border border-gray-300 rounded-lg"
                      rows={3}
                      placeholder="Quest story and background..."
                    />
                  </div>

                  <div>
                    <label className="block text-sm font-medium text-gray-700 mb-2">Status</label>
                    <select
                      value={questForm.status}
                      onChange={(e) => setQuestForm({ ...questForm, status: e.target.value as any })}
                      className="w-full px-3 py-2 border border-gray-300 rounded-lg"
                    >
                      <option value="not_started">Not Started</option>
                      <option value="in_progress">In Progress</option>
                      <option value="completed">Completed</option>
                      <option value="failed">Failed</option>
                    </select>
                  </div>

                  {/* Objectives */}
                  <div>
                    <div className="flex justify-between items-center mb-2">
                      <label className="block text-sm font-medium text-gray-700">Objectives</label>
                      <button onClick={addObjective} className="text-sm text-indigo-600 hover:text-indigo-800">
                        + Add Objective
                      </button>
                    </div>
                    {questForm.objectives.map((obj, idx) => (
                      <div key={idx} className="mb-2">
                        <input
                          type="text"
                          value={obj.text}
                          onChange={(e) => {
                            const newObjectives = [...questForm.objectives];
                            newObjectives[idx].text = e.target.value;
                            setQuestForm({ ...questForm, objectives: newObjectives });
                          }}
                          className="w-full px-3 py-2 border border-gray-300 rounded-lg text-sm"
                          placeholder="Objective description"
                        />
                      </div>
                    ))}
                  </div>

                  {/* Rewards */}
                  <div>
                    <label className="block text-sm font-medium text-gray-700 mb-2">Rewards</label>
                    <div className="grid grid-cols-3 gap-3">
                      <div>
                        <label className="text-xs text-gray-600">Experience</label>
                        <input
                          type="number"
                          value={questForm.rewards.experience}
                          onChange={(e) => setQuestForm({
                            ...questForm,
                            rewards: { ...questForm.rewards, experience: parseInt(e.target.value) || 0 }
                          })}
                          className="w-full px-2 py-1 border border-gray-300 rounded text-sm"
                          min="0"
                        />
                      </div>
                      <div>
                        <label className="text-xs text-gray-600">Gold</label>
                        <input
                          type="number"
                          value={questForm.rewards.gold}
                          onChange={(e) => setQuestForm({
                            ...questForm,
                            rewards: { ...questForm.rewards, gold: parseInt(e.target.value) || 0 }
                          })}
                          className="w-full px-2 py-1 border border-gray-300 rounded text-sm"
                          min="0"
                        />
                      </div>
                      <div>
                        <label className="text-xs text-gray-600">Items</label>
                        <input
                          type="text"
                          value={questForm.rewards.items}
                          onChange={(e) => setQuestForm({
                            ...questForm,
                            rewards: { ...questForm.rewards, items: e.target.value }
                          })}
                          className="w-full px-2 py-1 border border-gray-300 rounded text-sm"
                          placeholder="Item names"
                        />
                      </div>
                    </div>
                  </div>

                  {/* Prerequisites */}
                  <div>
                    <div className="flex justify-between items-center mb-2">
                      <label className="block text-sm font-medium text-gray-700">Prerequisites</label>
                      <button onClick={addPrerequisite} className="text-sm text-indigo-600 hover:text-indigo-800">
                        + Add Prerequisite
                      </button>
                    </div>
                    {questForm.prerequisites.map((prereq, idx) => (
                      <div key={idx} className="mb-2">
                        <input
                          type="text"
                          value={prereq}
                          onChange={(e) => {
                            const newPrereqs = [...questForm.prerequisites];
                            newPrereqs[idx] = e.target.value;
                            setQuestForm({ ...questForm, prerequisites: newPrereqs });
                          }}
                          className="w-full px-3 py-2 border border-gray-300 rounded-lg text-sm"
                          placeholder="Prerequisite quest or requirement"
                        />
                      </div>
                    ))}
                  </div>

                  <div className="flex justify-end space-x-4 pt-4">
                    <button
                      onClick={() => setShowQuestModal(false)}
                      className="px-6 py-2 border border-gray-300 rounded-lg hover:bg-gray-50"
                    >
                      Cancel
                    </button>
                    <button
                      onClick={handleManualQuestSubmit}
                      disabled={!questForm.title}
                      className="px-6 py-2 bg-indigo-600 text-white rounded-lg hover:bg-indigo-700 disabled:opacity-50"
                    >
                      {editingQuestId ? 'Update Quest' : 'Create Quest'}
                    </button>
                  </div>
                </div>
              )}

              {/* AI Generate Form */}
              {questMode === 'ai' && (
                <div className="space-y-6">
                  <div>
                    <label className="block text-sm font-medium text-gray-700 mb-2">
                      Describe the quest you want to create
                    </label>
                    <textarea
                      value={aiQuestPrompt}
                      onChange={(e) => setAiQuestPrompt(e.target.value)}
                      className="w-full px-3 py-2 border border-gray-300 rounded-lg"
                      rows={6}
                      placeholder="Example: Create a main quest where the player must retrieve a stolen artifact from a dragon's lair. Include 3 objectives: find the dragon's location, defeat the dragon guardians, and recover the artifact. Reward with 500 XP, 100 gold, and a legendary sword..."
                    />
                  </div>

                  <div className="bg-blue-50 p-4 rounded-lg">
                    <h4 className="font-medium text-blue-900 mb-2">Tips for AI Generation:</h4>
                    <ul className="text-sm text-blue-800 space-y-1 list-disc list-inside">
                      <li>Specify the quest type (main, side, daily, etc.)</li>
                      <li>Describe the story and goals clearly</li>
                      <li>List specific objectives you want included</li>
                      <li>Mention the rewards (XP, gold, items)</li>
                      <li>Include any prerequisites or level requirements</li>
                    </ul>
                  </div>

                  <div className="flex justify-end space-x-4 pt-4">
                    <button
                      onClick={() => setShowQuestModal(false)}
                      className="px-6 py-2 border border-gray-300 rounded-lg hover:bg-gray-50"
                    >
                      Cancel
                    </button>
                    <button
                      onClick={handleAiQuestGenerate}
                      disabled={!aiQuestPrompt.trim() || aiQuestLoading}
                      className="px-6 py-2 bg-indigo-600 text-white rounded-lg hover:bg-indigo-700 disabled:opacity-50"
                    >
                      {aiQuestLoading ? 'Generating...' : 'Generate with AI'}
                    </button>
                  </div>
                </div>
              )}
            </div>
          </div>
        </div>
      )}

      {/* Outline Creation Modal */}
      {showOutlineModal && (
        <div className="fixed inset-0 bg-black bg-opacity-50 flex items-center justify-center z-50 p-4">
          <div className="bg-white rounded-lg max-w-4xl w-full max-h-[90vh] overflow-y-auto">
            <div className="p-6">
              <div className="flex justify-between items-center mb-6">
                <h2 className="text-2xl font-bold">Create Book Outline</h2>
                <button
                  onClick={() => setShowOutlineModal(false)}
                  className="text-gray-500 hover:text-gray-700 text-2xl"
                >
                  ×
                </button>
              </div>

              {/* Mode Toggle */}
              <div className="flex space-x-4 mb-6 border-b">
                <button
                  onClick={() => setOutlineMode('manual')}
                  className={`pb-2 px-4 font-medium ${
                    outlineMode === 'manual'
                      ? 'border-b-2 border-indigo-600 text-indigo-600'
                      : 'text-gray-500 hover:text-gray-700'
                  }`}
                >
                  Manual Entry
                </button>
                <button
                  onClick={() => setOutlineMode('ai')}
                  className={`pb-2 px-4 font-medium ${
                    outlineMode === 'ai'
                      ? 'border-b-2 border-indigo-600 text-indigo-600'
                      : 'text-gray-500 hover:text-gray-700'
                  }`}
                >
                  AI Generate
                </button>
              </div>

              {/* Manual Entry Form */}
              {outlineMode === 'manual' && (
                <div className="space-y-6">
                  {/* Basic Info */}
                  <div className="space-y-4">
                    <div>
                      <label className="block text-sm font-medium text-gray-700 mb-2">
                        Outline Title <span className="text-red-500">*</span>
                      </label>
                      <input
                        type="text"
                        value={manualOutlineForm.title}
                        onChange={(e) => setManualOutlineForm({ ...manualOutlineForm, title: e.target.value })}
                        className="w-full px-3 py-2 border border-gray-300 rounded-lg"
                        placeholder="e.g., Main Story Arc"
                      />
                    </div>
                    <div>
                      <label className="block text-sm font-medium text-gray-700 mb-2">Description</label>
                      <textarea
                        value={manualOutlineForm.description}
                        onChange={(e) => setManualOutlineForm({ ...manualOutlineForm, description: e.target.value })}
                        className="w-full px-3 py-2 border border-gray-300 rounded-lg"
                        rows={2}
                        placeholder="Brief description of this outline"
                      />
                    </div>
                  </div>

                  {/* Acts and Chapters */}
                  <div className="space-y-4">
                    <div className="flex justify-between items-center">
                      <h3 className="font-semibold text-lg">Story Structure</h3>
                      <button
                        onClick={addAct}
                        className="px-3 py-1 bg-green-600 text-white text-sm rounded hover:bg-green-700"
                      >
                        + Add Act
                      </button>
                    </div>

                    {manualOutlineForm.structure.map((act, actIdx) => (
                      <div key={actIdx} className="border border-gray-300 rounded-lg p-4 space-y-3">
                        <div className="flex justify-between items-start">
                          <div className="flex-1 space-y-2">
                            <input
                              type="text"
                              value={act.title}
                              onChange={(e) => updateAct(actIdx, 'title', e.target.value)}
                              className="w-full px-3 py-2 border border-gray-300 rounded"
                              placeholder="Act title"
                            />
                            <textarea
                              value={act.description}
                              onChange={(e) => updateAct(actIdx, 'description', e.target.value)}
                              className="w-full px-3 py-2 border border-gray-300 rounded"
                              rows={2}
                              placeholder="Act description"
                            />
                          </div>
                          <button
                            onClick={() => removeAct(actIdx)}
                            className="ml-2 text-red-600 hover:text-red-800 text-sm"
                          >
                            Remove
                          </button>
                        </div>

                        {/* Chapters */}
                        <div className="ml-4 space-y-2">
                          <div className="flex justify-between items-center">
                            <h4 className="font-medium text-sm text-gray-700">Chapters</h4>
                            <button
                              onClick={() => addChapter(actIdx)}
                              className="px-2 py-1 bg-blue-600 text-white text-xs rounded hover:bg-blue-700"
                            >
                              + Add Chapter
                            </button>
                          </div>

                          {act.chapters?.map((chapter, chIdx) => (
                            <div key={chIdx} className="bg-gray-50 p-3 rounded space-y-2">
                              <div className="flex justify-between items-start">
                                <div className="flex-1 space-y-2">
                                  <div className="flex gap-2">
                                    <input
                                      type="number"
                                      value={chapter.number}
                                      onChange={(e) => updateChapter(actIdx, chIdx, 'number', e.target.value)}
                                      className="w-20 px-2 py-1 border border-gray-300 rounded text-sm"
                                      placeholder="Ch #"
                                    />
                                    <input
                                      type="text"
                                      value={chapter.title}
                                      onChange={(e) => updateChapter(actIdx, chIdx, 'title', e.target.value)}
                                      className="flex-1 px-2 py-1 border border-gray-300 rounded text-sm"
                                      placeholder="Chapter title"
                                    />
                                  </div>
                                  <textarea
                                    value={chapter.summary}
                                    onChange={(e) => updateChapter(actIdx, chIdx, 'summary', e.target.value)}
                                    className="w-full px-2 py-1 border border-gray-300 rounded text-sm"
                                    rows={2}
                                    placeholder="Chapter summary"
                                  />
                                </div>
                                <button
                                  onClick={() => removeChapter(actIdx, chIdx)}
                                  className="ml-2 text-red-600 hover:text-red-800 text-xs"
                                >
                                  Remove
                                </button>
                              </div>
                            </div>
                          ))}
                        </div>
                      </div>
                    ))}
                  </div>

                  {/* Notes */}
                  <div>
                    <label className="block text-sm font-medium text-gray-700 mb-2">Notes</label>
                    <textarea
                      value={manualOutlineForm.notes}
                      onChange={(e) => setManualOutlineForm({ ...manualOutlineForm, notes: e.target.value })}
                      className="w-full px-3 py-2 border border-gray-300 rounded-lg"
                      rows={3}
                      placeholder="Additional notes about this outline"
                    />
                  </div>

                  {/* Submit Buttons */}
                  <div className="flex justify-end space-x-4 pt-4">
                    <button
                      onClick={() => setShowOutlineModal(false)}
                      className="px-6 py-2 border border-gray-300 rounded-lg hover:bg-gray-50"
                    >
                      Cancel
                    </button>
                    <button
                      onClick={handleManualOutlineSubmit}
                      disabled={!manualOutlineForm.title.trim()}
                      className="px-6 py-2 bg-indigo-600 text-white rounded-lg hover:bg-indigo-700 disabled:opacity-50"
                    >
                      Create Outline
                    </button>
                  </div>
                </div>
              )}

              {/* AI Generate Form */}
              {outlineMode === 'ai' && (
                <div className="space-y-6">
                  <div>
                    <label className="block text-sm font-medium text-gray-700 mb-2">
                      Describe the outline you want to create
                    </label>
                    <textarea
                      value={aiOutlinePrompt}
                      onChange={(e) => setAiOutlinePrompt(e.target.value)}
                      className="w-full px-3 py-2 border border-gray-300 rounded-lg"
                      rows={6}
                      placeholder="Example: Create a 3-act structure for a fantasy adventure. Include 20 chapters total with the existing characters going on quests to save the kingdom. Incorporate the world locations and factions we've established..."
                    />
                  </div>

                  <div>
                    <label className="block text-sm font-medium text-gray-700 mb-2">
                      Number of Chapters
                    </label>
                    <input
                      type="number"
                      value={aiOutlineNumChapters}
                      onChange={(e) => setAiOutlineNumChapters(parseInt(e.target.value) || 10)}
                      min="1"
                      max="100"
                      className="w-full px-3 py-2 border border-gray-300 rounded-lg"
                      placeholder="10"
                    />
                    <p className="text-sm text-gray-500 mt-1">
                      The AI will generate approximately this many chapters divided across acts (default: 10)
                    </p>
                  </div>

                  <div className="bg-blue-50 p-4 rounded-lg">
                    <h4 className="font-medium text-blue-900 mb-2">How AI Outline Generation Works:</h4>
                    <ul className="text-sm text-blue-800 space-y-1 list-disc list-inside">
                      <li>The AI will analyze your existing <strong>characters</strong>, <strong>quests</strong>, and <strong>world states</strong></li>
                      <li>It creates a cohesive outline that weaves these elements together</li>
                      <li>Specify the structure you want (acts, number of chapters, story arc)</li>
                      <li>The AI ensures character development and quest progression align with the story</li>
                      <li>You can generate multiple outlines and choose the best one!</li>
                    </ul>
                  </div>

                  <div className="bg-yellow-50 p-4 rounded-lg border border-yellow-200">
                    <h4 className="font-medium text-yellow-900 mb-2">Tips for Better Outlines:</h4>
                    <ul className="text-sm text-yellow-800 space-y-1 list-disc list-inside">
                      <li>Mention the overall story arc or theme</li>
                      <li>Specify how many acts or parts you want</li>
                      <li>Indicate the desired chapter count</li>
                      <li>Reference specific characters or quests you want featured</li>
                      <li>Describe the pacing (fast-paced action, slow burn, etc.)</li>
                    </ul>
                  </div>

                  <div className="flex justify-end space-x-4 pt-4">
                    <button
                      onClick={() => setShowOutlineModal(false)}
                      className="px-6 py-2 border border-gray-300 rounded-lg hover:bg-gray-50"
                    >
                      Cancel
                    </button>
                    <button
                      onClick={handleAiOutlineGenerate}
                      disabled={!aiOutlinePrompt.trim() || aiOutlineLoading}
                      className="px-6 py-2 bg-indigo-600 text-white rounded-lg hover:bg-indigo-700 disabled:opacity-50"
                    >
                      {aiOutlineLoading ? 'Generating Outline...' : 'Generate with AI'}
                    </button>
                  </div>
                </div>
              )}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
