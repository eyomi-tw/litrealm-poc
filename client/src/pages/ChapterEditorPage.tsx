import { useEffect, useState } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import { chaptersApi, outlinesApi } from '../services/api';
import type { Chapter, ChapterSnapshot, Outline } from '../types';
import CharacterStateCard from '../components/snapshots/CharacterStateCard';

export default function ChapterEditorPage() {
  const { projectId, chapterId } = useParams<{ projectId: string; chapterId: string }>();
  const navigate = useNavigate();
  const [chapter, setChapter] = useState<Chapter | null>(null);
  const [allChapters, setAllChapters] = useState<Chapter[]>([]);
  const [outline, setOutline] = useState<Outline | null>(null);
  const [content, setContent] = useState('');
  const [title, setTitle] = useState('');
  const [originalContent, setOriginalContent] = useState('');
  const [originalTitle, setOriginalTitle] = useState('');
  const [isSaving, setIsSaving] = useState(false);
  const [isGenerating, setIsGenerating] = useState(false);
  const [isCompleting, setIsCompleting] = useState(false);
  const [isVerifying, setIsVerifying] = useState(false);
  const [snapshots, setSnapshots] = useState<ChapterSnapshot[]>([]);
  const [showSnapshots, setShowSnapshots] = useState(false);
  const [targetWordCount, setTargetWordCount] = useState(2500);
  const [validationWarnings, setValidationWarnings] = useState<any>(null);
  const [fullValidationResults, setFullValidationResults] = useState<any>(null);

  useEffect(() => {
    if (chapterId && projectId) {
      // Clear validation results when switching chapters
      setValidationWarnings(null);
      setFullValidationResults(null);

      // Load the current chapter
      chaptersApi.get(chapterId).then((data) => {
        setChapter(data);
        setContent(data.content);
        setTitle(data.title);
        setOriginalContent(data.content);
        setOriginalTitle(data.title);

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

      // Load all chapters in the project for navigation
      chaptersApi.listByProject(projectId).then((chapters) => {
        setAllChapters(chapters.sort((a, b) => a.order - b.order));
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
  }, [chapterId, projectId]);

  const handleSave = async () => {
    if (!chapterId) return;
    setIsSaving(true);
    try {
      const result = await chaptersApi.update(chapterId, {
        title,
        content,
        word_count: content.split(/\s+/).filter(Boolean).length,
      });

      // Check for validation warnings
      console.log('Save result:', result);
      console.log('Validation data:', result.validation);

      if (result.validation) {
        console.log('Setting validation warnings:', result.validation);
        setValidationWarnings(result.validation);
      } else {
        console.log('No validation warnings returned');
        setValidationWarnings(null);
      }

      // Update original content after successful save
      setOriginalContent(content);
      setOriginalTitle(title);

      alert('Chapter saved!');
    } catch (error) {
      console.error('Save error:', error);
      alert('Failed to save chapter');
    }
    setIsSaving(false);
  };

  const hasUnsavedChanges = () => {
    return content !== originalContent || title !== originalTitle;
  };

  const checkUnsavedChanges = (): boolean => {
    if (hasUnsavedChanges()) {
      return window.confirm(
        'You have unsaved changes. Do you want to leave without saving?'
      );
    }
    return true;
  };

  const handleNavigateToChapter = (targetChapterId: string) => {
    if (checkUnsavedChanges()) {
      navigate(`/projects/${projectId}/chapters/${targetChapterId}`);
    }
  };

  const handlePreviousChapter = () => {
    if (!chapter || allChapters.length === 0) return;
    const currentIndex = allChapters.findIndex(ch => ch.id === chapter.id);
    if (currentIndex > 0) {
      const previousChapter = allChapters[currentIndex - 1];
      handleNavigateToChapter(previousChapter.id);
    }
  };

  const handleNextChapter = () => {
    if (!chapter || allChapters.length === 0) return;
    const currentIndex = allChapters.findIndex(ch => ch.id === chapter.id);
    if (currentIndex < allChapters.length - 1) {
      const nextChapter = allChapters[currentIndex + 1];
      handleNavigateToChapter(nextChapter.id);
    }
  };

  const handleBack = () => {
    if (checkUnsavedChanges()) {
      navigate(`/projects/${projectId}`, { state: { tab: 'chapters' } });
    }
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

  const handleVerifyChapter = async () => {
    if (!chapterId) return;

    setIsVerifying(true);
    try {
      const result = await chaptersApi.verifyChapter(chapterId, targetWordCount);

      // Transform backend response to frontend format
      const allIssues = (result.individual_results
        ?.filter((r: any) => !r.passed || (r.issues && r.issues.length > 0))
        .flatMap((r: any) => r.issues?.map((issue: string, idx: number) => ({
          type: r.agent_name,
          message: issue,
          severity: r.is_critical ? 'error' : 'warning',
          suggestion: r.suggestions?.[idx] || ''
        })) || []) || [])
        .sort((a: any, b: any) => {
          // Sort errors before warnings
          if (a.severity === 'error' && b.severity !== 'error') return -1;
          if (a.severity !== 'error' && b.severity === 'error') return 1;
          return 0;
        });

      const transformedResults = {
        score: result.overall?.score || 0,
        summary: result.overall?.details?.summary || '',
        checks_passed: result.individual_results
          ?.filter((r: any) => r.passed && (!r.issues || r.issues.length === 0))
          .map((r: any) => r.agent_name) || [],
        issues: allIssues,
        errorCount: allIssues.filter((i: any) => i.severity === 'error').length,
        warningCount: allIssues.filter((i: any) => i.severity === 'warning').length,
        // Keep raw results for debugging
        raw: result
      };

      setFullValidationResults(transformedResults);

      // Show summary alert
      const issueCount = transformedResults.issues.length;
      const passedCount = transformedResults.checks_passed.length;
      alert(`Verification complete!\n\n✓ ${passedCount} checks passed\n${issueCount > 0 ? `⚠ ${issueCount} issues found` : '✓ No issues found'}\n\nOverall Score: ${(transformedResults.score * 100).toFixed(0)}%\n\nSee detailed results below.`);
    } catch (error: any) {
      console.error('Verification error:', error);
      alert('Failed to verify chapter. Please try again.');
    }
    setIsVerifying(false);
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
      const updatesMsg = result.characters_updated || result.quests_updated
        ? ` Updated ${result.characters_updated || 0} characters and ${result.quests_updated || 0} quests with final progression.`
        : '';
      alert(`Chapter marked as complete! Captured ${result.characters_captured} character states.${updatesMsg}`);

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
    <div className="min-h-screen bg-gray-50">
      {/* Fixed Header */}
      <div className="bg-white border-b border-gray-200 sticky top-0 z-10 shadow-sm">
        <div className="max-w-full mx-auto px-6 py-4">
          <div className="flex justify-between items-center">
            <div className="flex gap-3 items-center">
              <button
                onClick={handleBack}
                className="text-indigo-600 hover:text-indigo-800 font-medium"
              >
                ← Back to Chapters
              </button>
              {allChapters.length > 1 && (
                <div className="flex gap-2 ml-4 border-l pl-4 border-gray-300">
                  <button
                    onClick={handlePreviousChapter}
                    disabled={allChapters.findIndex(ch => ch.id === chapter.id) === 0}
                    className="px-3 py-1 text-sm bg-gray-100 hover:bg-gray-200 disabled:opacity-50 disabled:cursor-not-allowed rounded"
                    title="Previous chapter"
                  >
                    ← Previous
                  </button>
                  <span className="text-sm text-gray-600 self-center">
                    {allChapters.findIndex(ch => ch.id === chapter.id) + 1} / {allChapters.length}
                  </span>
                  <button
                    onClick={handleNextChapter}
                    disabled={allChapters.findIndex(ch => ch.id === chapter.id) === allChapters.length - 1}
                    className="px-3 py-1 text-sm bg-gray-100 hover:bg-gray-200 disabled:opacity-50 disabled:cursor-not-allowed rounded"
                    title="Next chapter"
                  >
                    Next →
                  </button>
                </div>
              )}
            </div>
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
                  onChange={(e) => setTargetWordCount(Math.max(100, Math.min(5000, parseInt(e.target.value) || 2500)))}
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
            onClick={handleVerifyChapter}
            disabled={isSaving || isGenerating || isCompleting || isVerifying}
            className="bg-blue-600 text-white px-6 py-2 rounded-lg hover:bg-blue-700 disabled:opacity-50"
          >
            {isVerifying ? 'Verifying...' : '🔍 Verify'}
          </button>
          <button
            onClick={handleCompleteChapter}
            disabled={isSaving || isGenerating || isCompleting || isVerifying}
            className="bg-purple-600 text-white px-6 py-2 rounded-lg hover:bg-purple-700 disabled:opacity-50"
          >
            {isCompleting ? 'Completing...' : '✓ Mark as Complete'}
          </button>
          <button
            onClick={handleSave}
            disabled={isSaving || isGenerating || isCompleting || isVerifying}
            className="bg-indigo-600 text-white px-6 py-2 rounded-lg hover:bg-indigo-700 disabled:opacity-50"
          >
            {isSaving ? 'Saving...' : 'Save'}
          </button>
            </div>
          </div>
        </div>
      </div>

      {/* Two-Column Layout */}
      <div className="flex gap-6 px-6 py-6">
        {/* Left Sidebar - Validation Results (sticky) */}
        <div className="w-96 flex-shrink-0">
          <div className="sticky top-24 space-y-4 max-h-[calc(100vh-8rem)] overflow-y-auto">
            {/* Quick Validation Warnings */}
            {validationWarnings && (validationWarnings.warnings?.length > 0 || validationWarnings.errors?.length > 0 || validationWarnings.info?.length > 0) && (
              <div className="p-4 bg-yellow-50 border-l-4 border-yellow-500 rounded shadow-sm">
                <div className="flex items-center justify-between mb-2">
                  <h4 className="font-semibold text-sm text-yellow-900 flex items-center gap-2">
                    ⚠️ Quick Validation
                  </h4>
                  <button
                    onClick={() => setValidationWarnings(null)}
                    className="text-yellow-600 hover:text-yellow-800 text-xs"
                  >
                    ×
                  </button>
                </div>

                {validationWarnings.errors?.length > 0 && (
                  <div className="mb-3">
                    <h5 className="text-xs font-semibold text-red-700 mb-1">Errors:</h5>
                    {validationWarnings.errors.map((err: any, idx: number) => (
                      <div key={idx} className="text-sm text-red-700 mb-1">
                        • {err.message}
                        {err.suggestion && <span className="text-red-600 text-xs block ml-3">→ {err.suggestion}</span>}
                      </div>
                    ))}
                  </div>
                )}

                {validationWarnings.warnings?.length > 0 && (
                  <div className="mb-3">
                    <h5 className="text-xs font-semibold text-yellow-800 mb-1">Warnings:</h5>
                    {validationWarnings.warnings.map((warn: any, idx: number) => (
                      <div key={idx} className="text-sm text-yellow-800 mb-1">
                        • {warn.message}
                        {warn.suggestion && <span className="text-yellow-700 text-xs block ml-3">→ {warn.suggestion}</span>}
                      </div>
                    ))}
                  </div>
                )}

                {validationWarnings.info?.length > 0 && (
                  <div>
                    <h5 className="text-xs font-semibold text-blue-800 mb-1">Info:</h5>
                    {validationWarnings.info.map((info: any, idx: number) => (
                      <div key={idx} className="text-sm text-blue-700 mb-1">
                        • {info.message}
                        {info.suggestion && <span className="text-blue-600 text-xs block ml-3">→ {info.suggestion}</span>}
                      </div>
                    ))}
                  </div>
                )}
              </div>
            )}

            {/* Full AI Validation Results */}
            {fullValidationResults && (
              <div className="p-4 bg-gradient-to-r from-blue-50 to-indigo-50 border-2 border-indigo-300 rounded shadow-md">
                <div className="flex items-center justify-between mb-3">
                  <h4 className="font-bold text-base text-indigo-900">
                    🔍 AI Validation
                  </h4>
                  <button
                    onClick={() => setFullValidationResults(null)}
                    className="text-indigo-600 hover:text-indigo-800 text-lg font-bold"
                  >
                    ×
                  </button>
                </div>

                {/* Summary Stats */}
                <div className="grid grid-cols-3 gap-2 mb-3">
                  <div className="bg-white p-2 rounded border border-red-200 text-center">
                    <div className="text-xl font-bold text-red-600">{fullValidationResults.errorCount || 0}</div>
                    <div className="text-[10px] text-gray-600">Errors</div>
                  </div>
                  <div className="bg-white p-2 rounded border border-yellow-200 text-center">
                    <div className="text-xl font-bold text-yellow-600">{fullValidationResults.warningCount || 0}</div>
                    <div className="text-[10px] text-gray-600">Warnings</div>
                  </div>
                  <div className="bg-white p-2 rounded border border-blue-200 text-center">
                    <div className="text-xl font-bold text-blue-600">{((fullValidationResults.score || 0) * 100).toFixed(0)}%</div>
                    <div className="text-[10px] text-gray-600">Score</div>
                  </div>
                </div>

                {/* Issues */}
                {fullValidationResults.issues && fullValidationResults.issues.length > 0 && (
                  <div className="mb-3">
                    <h5 className="font-semibold text-xs text-red-800 mb-2">🚨 Issues:</h5>
                    <div className="space-y-1.5">
                      {fullValidationResults.issues.map((issue: any, idx: number) => (
                        <div key={idx} className="bg-white p-2 rounded border-l-4 border-red-500 text-xs">
                          <div className="flex items-start gap-1.5">
                            <span className={`text-[9px] font-bold px-1.5 py-0.5 rounded ${
                              issue.severity === 'error' ? 'bg-red-100 text-red-800' :
                              issue.severity === 'warning' ? 'bg-yellow-100 text-yellow-800' :
                              'bg-blue-100 text-blue-800'
                            }`}>
                              {issue.severity?.toUpperCase() || 'INFO'}
                            </span>
                            <div className="flex-1">
                              <div className="font-semibold text-gray-900">{issue.type}</div>
                              <div className="text-gray-700 mt-0.5">{issue.message}</div>
                              {issue.suggestion && (
                                <div className="text-[10px] text-gray-600 mt-1 pl-2 border-l border-gray-300">
                                  💡 {issue.suggestion}
                                </div>
                              )}
                            </div>
                          </div>
                        </div>
                      ))}
                    </div>
                  </div>
                )}

                {/* Passed Checks */}
                {fullValidationResults.checks_passed && fullValidationResults.checks_passed.length > 0 && (
                  <div>
                    <h5 className="font-semibold text-xs text-green-800 mb-2">✓ Clean Checks:</h5>
                    <div className="grid grid-cols-1 gap-1">
                      {fullValidationResults.checks_passed.map((check: string, idx: number) => (
                        <div key={idx} className="bg-white p-1.5 rounded border border-green-200 text-[10px] text-green-700">
                          ✓ {check}
                        </div>
                      ))}
                    </div>
                  </div>
                )}
              </div>
            )}
          </div>
        </div>

        {/* Right Content Area - Chapter Editor */}
        <div className="flex-1">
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

        {/* Close Right Content Area */}
      </div>

      {/* Close Two-Column Layout */}
      </div>
    </div>
  );
}
