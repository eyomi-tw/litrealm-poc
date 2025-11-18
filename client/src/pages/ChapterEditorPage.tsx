import { useEffect, useState } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import { chaptersApi, outlinesApi } from '../services/api';
import type { Chapter, ChapterSnapshot, Outline } from '../types';
import CharacterStateCard from '../components/snapshots/CharacterStateCard';

export default function ChapterEditorPage() {
  const { projectId, chapterId } = useParams<{ projectId: string; chapterId: string }>();
  const navigate = useNavigate();
  const [chapter, setChapter] = useState<Chapter | null>(null);
  const [outline, setOutline] = useState<Outline | null>(null);
  const [content, setContent] = useState('');
  const [title, setTitle] = useState('');
  const [isSaving, setIsSaving] = useState(false);
  const [isGenerating, setIsGenerating] = useState(false);
  const [isCompleting, setIsCompleting] = useState(false);
  const [snapshots, setSnapshots] = useState<ChapterSnapshot[]>([]);
  const [showSnapshots, setShowSnapshots] = useState(false);
  const [targetWordCount, setTargetWordCount] = useState(450);

  useEffect(() => {
    if (chapterId) {
      chaptersApi.get(chapterId).then((data) => {
        setChapter(data);
        setContent(data.content);
        setTitle(data.title);

        // Load outline if chapter is linked to one
        if (data.outline_id) {
          outlinesApi.get(data.outline_id).then((outlineData) => {
            setOutline(outlineData);
          }).catch(() => {
            // Outline might have been deleted
            setOutline(null);
          });
        }
      });
      // Load snapshots
      chaptersApi.getSnapshots(chapterId).then((data) => {
        setSnapshots(data);
        if (data.length > 0) {
          setShowSnapshots(true);
        }
      }).catch(() => {
        // Snapshots might not exist yet, that's ok
        setSnapshots([]);
      });
    }
  }, [chapterId]);

  const handleSave = async () => {
    if (!chapterId) return;
    setIsSaving(true);
    try {
      await chaptersApi.update(chapterId, {
        title,
        content,
        word_count: content.split(/\s+/).filter(Boolean).length,
      });
      alert('Chapter saved!');
    } catch (error) {
      alert('Failed to save chapter');
    }
    setIsSaving(false);
  };

  const handleBack = () => {
    navigate(`/projects/${projectId}`);
  };

  const handleGenerateContent = async () => {
    if (!chapterId || !projectId) return;

    const confirmGenerate = window.confirm(
      content.trim()
        ? 'This will replace the current content. Continue?'
        : 'Generate chapter content based on the summary?'
    );

    if (!confirmGenerate) return;

    setIsGenerating(true);
    try {
      const generatedChapter = await chaptersApi.generateContent(chapterId, projectId, targetWordCount);
      setContent(generatedChapter.content);

      // Reload snapshots after generation
      const newSnapshots = await chaptersApi.getSnapshots(chapterId);
      setSnapshots(newSnapshots);
      if (newSnapshots.length > 0) {
        setShowSnapshots(true);
      }

      alert('Chapter content generated successfully! Review and edit as needed.');
    } catch (error) {
      console.error('AI generation error:', error);
      alert('Failed to generate chapter content. Please try again.');
    }
    setIsGenerating(false);
  };

  const handleCompleteChapter = async () => {
    if (!chapterId) return;

    const confirmComplete = window.confirm(
      'Mark this chapter as complete? This will capture the final character states and enable progression tracking.'
    );

    if (!confirmComplete) return;

    setIsCompleting(true);
    try {
      const result = await chaptersApi.completeChapter(chapterId);
      alert(`Chapter marked as complete! Captured ${result.characters_captured} character states.`);

      // Reload snapshots to show END snapshot
      const newSnapshots = await chaptersApi.getSnapshots(chapterId);
      setSnapshots(newSnapshots);
      setShowSnapshots(true);
    } catch (error: any) {
      console.error('Complete chapter error:', error);
      const errorMessage = error.response?.data?.detail || 'Failed to complete chapter';
      alert(errorMessage);
    }
    setIsCompleting(false);
  };

  if (!chapter) {
    return <div>Loading...</div>;
  }

  return (
    <div className="max-w-4xl mx-auto">
      <div className="flex justify-between items-center mb-6">
        <button
          onClick={handleBack}
          className="text-indigo-600 hover:text-indigo-800"
        >
          ← Back to Project
        </button>
        <div className="flex gap-3 items-center">
          {chapter.summary && (
            <>
              <div className="flex items-center gap-2">
                <label htmlFor="wordCount" className="text-sm text-gray-700 whitespace-nowrap">
                  Target Words:
                </label>
                <input
                  id="wordCount"
                  type="number"
                  min="100"
                  max="5000"
                  value={targetWordCount}
                  onChange={(e) => setTargetWordCount(Math.max(100, Math.min(5000, parseInt(e.target.value) || 450)))}
                  className="w-20 px-2 py-1 border border-gray-300 rounded text-sm"
                  disabled={isGenerating || isSaving || isCompleting}
                />
              </div>
              <button
                onClick={handleGenerateContent}
                disabled={isGenerating || isSaving || isCompleting}
                className="bg-green-600 text-white px-6 py-2 rounded-lg hover:bg-green-700 disabled:opacity-50 flex items-center gap-2"
              >
                {isGenerating ? (
                  <>
                    <svg className="animate-spin h-5 w-5" xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24">
                      <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4"></circle>
                      <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4zm2 5.291A7.962 7.962 0 014 12H0c0 3.042 1.135 5.824 3 7.938l3-2.647z"></path>
                    </svg>
                    Generating...
                  </>
                ) : (
                  <>✨ Generate with AI</>
                )}
              </button>
            </>
          )}
          <button
            onClick={handleCompleteChapter}
            disabled={isSaving || isGenerating || isCompleting}
            className="bg-purple-600 text-white px-6 py-2 rounded-lg hover:bg-purple-700 disabled:opacity-50"
          >
            {isCompleting ? 'Completing...' : '✓ Mark as Complete'}
          </button>
          <button
            onClick={handleSave}
            disabled={isSaving || isGenerating || isCompleting}
            className="bg-indigo-600 text-white px-6 py-2 rounded-lg hover:bg-indigo-700 disabled:opacity-50"
          >
            {isSaving ? 'Saving...' : 'Save'}
          </button>
        </div>
      </div>

      <div className="bg-white rounded-lg shadow-lg p-8">
        <input
          type="text"
          value={title}
          onChange={(e) => setTitle(e.target.value)}
          className="w-full text-3xl font-bold mb-6 border-none focus:ring-0 focus:outline-none"
          placeholder="Chapter Title"
        />

        {/* Outline Metadata */}
        {chapter.outline_id && outline && (
          <div className="mb-6 p-4 bg-purple-50 border-l-4 border-purple-500 rounded">
            <div className="flex items-center gap-2 mb-2">
              <span className="text-xl">📖</span>
              <h4 className="font-semibold text-sm text-purple-900">Part of Outline</h4>
            </div>
            <div className="text-sm text-purple-800">
              <div className="font-medium">{outline.title}</div>
              {chapter.act_number !== null && chapter.outline_chapter_number !== null && (
                <div className="mt-1 text-purple-700">
                  {(() => {
                    // Find the act and chapter info from outline structure
                    const act = outline.structure.find((s: any) =>
                      s.type === 'act' && s.chapters?.some((c: any) => c.number === chapter.outline_chapter_number)
                    );
                    if (act) {
                      return `${act.title} • Chapter ${chapter.outline_chapter_number}`;
                    }
                    return `Act ${chapter.act_number} • Chapter ${chapter.outline_chapter_number}`;
                  })()}
                </div>
              )}
            </div>
          </div>
        )}

        {chapter.summary && (
          <div className="mb-6 p-4 bg-blue-50 border-l-4 border-blue-500 rounded">
            <h4 className="font-semibold text-sm text-blue-900 mb-1">Summary</h4>
            <p className="text-sm text-blue-800">{chapter.summary}</p>
          </div>
        )}
        <textarea
          value={content}
          onChange={(e) => setContent(e.target.value)}
          className="w-full h-96 border-none focus:ring-0 focus:outline-none resize-none font-serif text-lg leading-relaxed"
          placeholder="Start writing your chapter..."
        />
        <div className="text-sm text-gray-500 mt-4">
          Word count: {content.split(/\s+/).filter(Boolean).length}
        </div>
      </div>

      {/* Character Progression Snapshots */}
      {showSnapshots && snapshots.length > 0 && (
        <div className="mt-8">
          <div className="flex items-center justify-between mb-4">
            <h2 className="text-2xl font-bold text-gray-900">Character Progression</h2>
            <button
              onClick={() => setShowSnapshots(!showSnapshots)}
              className="text-sm text-indigo-600 hover:text-indigo-800"
            >
              {showSnapshots ? 'Hide' : 'Show'} Progression
            </button>
          </div>

          <div className="bg-white rounded-lg shadow-lg p-6">
            {(() => {
              const startSnapshot = snapshots.find(s => s.snapshot_type === 'start');
              const endSnapshot = snapshots.find(s => s.snapshot_type === 'end');

              if (!startSnapshot) {
                return (
                  <div className="text-gray-500 text-center py-8">
                    No character progression data available yet.
                    <br />
                    Generate chapter content to create snapshots.
                  </div>
                );
              }

              const hasEndSnapshot = !!endSnapshot;

              return (
                <div>
                  <div className="mb-4 p-3 bg-blue-50 border-l-4 border-blue-500 rounded">
                    <p className="text-sm text-blue-800">
                      {hasEndSnapshot
                        ? 'Showing character states at chapter START vs END. Green highlights indicate progression.'
                        : 'Showing character states at chapter START. Complete the chapter to see progression.'}
                    </p>
                  </div>

                  <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
                    {startSnapshot.character_states.map((charState, idx) => {
                      const endCharState = hasEndSnapshot
                        ? endSnapshot.character_states.find(
                            cs => cs.character_id === charState.character_id
                          )
                        : undefined;

                      return (
                        <CharacterStateCard
                          key={charState.character_id || idx}
                          characterState={endCharState || charState}
                          comparisonState={charState}
                          showComparison={hasEndSnapshot}
                        />
                      );
                    })}
                  </div>

                  {startSnapshot.character_states.length === 0 && (
                    <div className="text-gray-500 text-center py-8">
                      No characters found in this chapter snapshot.
                    </div>
                  )}
                </div>
              );
            })()}
          </div>
        </div>
      )}
    </div>
  );
}
