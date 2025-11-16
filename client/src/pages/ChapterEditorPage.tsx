import { useEffect, useState } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import { chaptersApi } from '../services/api';
import type { Chapter } from '../types';

export default function ChapterEditorPage() {
  const { projectId, chapterId } = useParams<{ projectId: string; chapterId: string }>();
  const navigate = useNavigate();
  const [chapter, setChapter] = useState<Chapter | null>(null);
  const [content, setContent] = useState('');
  const [title, setTitle] = useState('');
  const [isSaving, setIsSaving] = useState(false);

  useEffect(() => {
    if (chapterId) {
      chaptersApi.get(chapterId).then((data) => {
        setChapter(data);
        setContent(data.content);
        setTitle(data.title);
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
        <button
          onClick={handleSave}
          disabled={isSaving}
          className="bg-indigo-600 text-white px-6 py-2 rounded-lg hover:bg-indigo-700 disabled:opacity-50"
        >
          {isSaving ? 'Saving...' : 'Save'}
        </button>
      </div>

      <div className="bg-white rounded-lg shadow-lg p-8">
        <input
          type="text"
          value={title}
          onChange={(e) => setTitle(e.target.value)}
          className="w-full text-3xl font-bold mb-6 border-none focus:ring-0 focus:outline-none"
          placeholder="Chapter Title"
        />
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
    </div>
  );
}
