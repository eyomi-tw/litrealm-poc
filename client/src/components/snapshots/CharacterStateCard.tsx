import React from 'react';
import type { CharacterState } from '../../types';

interface CharacterStateCardProps {
  characterState: CharacterState;
  comparisonState?: CharacterState;
  showComparison?: boolean;
}

const CharacterStateCard: React.FC<CharacterStateCardProps> = ({
  characterState,
  comparisonState,
  showComparison = false,
}) => {
  // Calculate stat changes if comparison is available
  const getStatChange = (statName: string): number => {
    if (!showComparison || !comparisonState) return 0;
    const currentValue = characterState.stats[statName] || 0;
    const previousValue = comparisonState.stats[statName] || 0;
    return currentValue - previousValue;
  };

  const getLevelChange = (): number => {
    if (!showComparison || !comparisonState) return 0;
    return characterState.level - comparisonState.level;
  };

  const getNewSkills = (): string[] => {
    if (!showComparison || !comparisonState) return [];
    const previousSkillNames = new Set(
      comparisonState.skills.map((s) => s.name)
    );
    return characterState.skills
      .filter((s) => !previousSkillNames.has(s.name))
      .map((s) => s.name);
  };

  const getNewItems = (): string[] => {
    if (!showComparison || !comparisonState) return [];
    const previousItems = new Map(
      comparisonState.inventory.map((i) => [i.item, i.quantity])
    );
    const newItems: string[] = [];

    characterState.inventory.forEach((item) => {
      const prevQuantity = previousItems.get(item.item) || 0;
      if (item.quantity > prevQuantity) {
        const diff = item.quantity - prevQuantity;
        newItems.push(diff > 1 ? `${item.item} (x${diff})` : item.item);
      }
    });

    return newItems;
  };

  const renderStatChange = (value: number) => {
    if (value === 0) return null;
    const color = value > 0 ? 'text-green-600' : 'text-red-600';
    const sign = value > 0 ? '+' : '';
    return <span className={`ml-2 text-sm font-semibold ${color}`}>{sign}{value}</span>;
  };

  const levelChange = getLevelChange();
  const newSkills = getNewSkills();
  const newItems = getNewItems();
  const statNames = ['strength', 'intelligence', 'agility', 'vitality'];

  return (
    <div className="bg-white rounded-lg shadow-md border border-gray-200 p-4">
      {/* Character Header */}
      <div className="flex items-center justify-between mb-4">
        <div>
          <h3 className="text-lg font-bold text-gray-900">{characterState.name}</h3>
          <p className="text-sm text-gray-600">
            Level {characterState.level} {characterState.class_name}
            {showComparison && levelChange !== 0 && (
              <span className="ml-2 text-sm font-semibold text-green-600">
                +{levelChange} Level{levelChange > 1 ? 's' : ''}
              </span>
            )}
          </p>
        </div>
      </div>

      {/* Stats Section */}
      <div className="mb-4">
        <h4 className="text-sm font-semibold text-gray-700 mb-2">Stats</h4>
        <div className="grid grid-cols-2 gap-2">
          {statNames.map((statName) => {
            const value = characterState.stats[statName] || 0;
            const change = getStatChange(statName);
            return (
              <div key={statName} className="flex items-center justify-between bg-gray-50 px-3 py-2 rounded">
                <span className="text-sm text-gray-700 capitalize">{statName}</span>
                <div className="flex items-center">
                  <span className="text-sm font-semibold text-gray-900">{value}</span>
                  {showComparison && renderStatChange(change)}
                </div>
              </div>
            );
          })}
        </div>
      </div>

      {/* Skills Section */}
      <div className="mb-4">
        <h4 className="text-sm font-semibold text-gray-700 mb-2">
          Skills ({characterState.skills.length})
        </h4>
        <div className="space-y-1 max-h-32 overflow-y-auto">
          {characterState.skills.map((skill, idx) => {
            const isNew = showComparison && newSkills.includes(skill.name);
            return (
              <div
                key={idx}
                className={`text-sm px-2 py-1 rounded ${
                  isNew ? 'bg-green-50 text-green-800 font-semibold' : 'bg-gray-50 text-gray-700'
                }`}
              >
                {skill.name} (Lvl {skill.level})
                {isNew && <span className="ml-2 text-xs">NEW!</span>}
              </div>
            );
          })}
        </div>
      </div>

      {/* Inventory Section */}
      <div>
        <h4 className="text-sm font-semibold text-gray-700 mb-2">
          Inventory ({characterState.inventory.length} items)
        </h4>
        <div className="space-y-1 max-h-32 overflow-y-auto">
          {characterState.inventory.slice(0, 5).map((item, idx) => {
            const isNew = showComparison && newItems.some(ni => ni.startsWith(item.item));
            return (
              <div
                key={idx}
                className={`text-sm px-2 py-1 rounded ${
                  isNew ? 'bg-green-50 text-green-800 font-semibold' : 'bg-gray-50 text-gray-700'
                }`}
              >
                {item.item} x{item.quantity}
                {item.rarity && <span className="ml-2 text-xs text-gray-500">({item.rarity})</span>}
                {isNew && <span className="ml-2 text-xs">NEW!</span>}
              </div>
            );
          })}
          {characterState.inventory.length > 5 && (
            <div className="text-xs text-gray-500 px-2 py-1">
              +{characterState.inventory.length - 5} more items...
            </div>
          )}
        </div>
      </div>

      {/* Progression Summary */}
      {showComparison && (levelChange > 0 || newSkills.length > 0 || newItems.length > 0) && (
        <div className="mt-4 pt-4 border-t border-gray-200">
          <h4 className="text-sm font-semibold text-green-700 mb-2">Chapter Progression</h4>
          <div className="space-y-1 text-sm text-gray-700">
            {levelChange > 0 && (
              <div className="flex items-center">
                <span className="text-green-600 font-semibold">+{levelChange}</span>
                <span className="ml-1">Level{levelChange > 1 ? 's' : ''}</span>
              </div>
            )}
            {newSkills.length > 0 && (
              <div className="flex items-center">
                <span className="text-green-600 font-semibold">+{newSkills.length}</span>
                <span className="ml-1">New Skill{newSkills.length > 1 ? 's' : ''}</span>
              </div>
            )}
            {newItems.length > 0 && (
              <div className="flex items-center">
                <span className="text-green-600 font-semibold">+{newItems.length}</span>
                <span className="ml-1">New Item{newItems.length > 1 ? 's' : ''}</span>
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  );
};

export default CharacterStateCard;
