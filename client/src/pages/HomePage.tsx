import { Link } from 'react-router-dom';
import { useAuthStore } from '../stores/useAuthStore';

export default function HomePage() {
  const { isAuthenticated } = useAuthStore();

  return (
    <div className="text-center py-16">
      <h1 className="text-5xl font-bold text-gray-900 mb-6">
        Welcome to LitRealm
      </h1>
      <p className="text-xl text-gray-600 mb-12 max-w-2xl mx-auto">
        An AI-powered platform for collaborative creation of litRPG (literary RPG) stories.
        Build immersive worlds, create dynamic characters, and craft epic adventures with AI assistance.
      </p>

      <div className="flex justify-center space-x-4 mb-16">
        {isAuthenticated ? (
          <Link
            to="/projects"
            className="bg-indigo-600 text-white px-8 py-3 rounded-lg text-lg font-medium hover:bg-indigo-700"
          >
            Go to Projects
          </Link>
        ) : (
          <>
            <Link
              to="/register"
              className="bg-indigo-600 text-white px-8 py-3 rounded-lg text-lg font-medium hover:bg-indigo-700"
            >
              Get Started
            </Link>
            <Link
              to="/login"
              className="bg-white text-indigo-600 px-8 py-3 rounded-lg text-lg font-medium border-2 border-indigo-600 hover:bg-indigo-50"
            >
              Login
            </Link>
          </>
        )}
      </div>

      <div className="grid md:grid-cols-3 gap-8 max-w-4xl mx-auto">
        <div className="bg-white p-6 rounded-lg shadow-lg">
          <div className="text-4xl mb-4">📖</div>
          <h3 className="text-xl font-bold mb-2">Write Collaboratively</h3>
          <p className="text-gray-600">
            Real-time collaboration with your team on chapters, characters, and world-building
          </p>
        </div>

        <div className="bg-white p-6 rounded-lg shadow-lg">
          <div className="text-4xl mb-4">🤖</div>
          <h3 className="text-xl font-bold mb-2">AI Assistant</h3>
          <p className="text-gray-600">
            Get help generating character stats, skills, items, and quest rewards
          </p>
        </div>

        <div className="bg-white p-6 rounded-lg shadow-lg">
          <div className="text-4xl mb-4">🎮</div>
          <h3 className="text-xl font-bold mb-2">LitRPG Tools</h3>
          <p className="text-gray-600">
            Manage characters, quests, world states, and game mechanics effortlessly
          </p>
        </div>
      </div>
    </div>
  );
}
