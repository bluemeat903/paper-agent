import { create } from 'zustand';

export interface Suggestion {
  id: string;
  original: string;
  rewritten: string;
  intent: string;
  timestamp: number;
  mode: 'latex' | 'doc';
  tone: string;
}

interface SuggestionsStore {
  suggestions: Suggestion[];
  addSuggestion: (s: Omit<Suggestion, 'id' | 'timestamp'>) => void;
  removeSuggestion: (id: string) => void;
  clearSuggestions: () => void;
  getSuggestionsForMode: (mode: 'latex' | 'doc') => Suggestion[];
}

export const useSuggestions = create<SuggestionsStore>((set, get) => ({
  suggestions: [],

  addSuggestion: (s) => {
    const newSuggestion: Suggestion = {
      ...s,
      id: `${Date.now()}-${Math.random().toString(36).substr(2, 9)}`,
      timestamp: Date.now(),
    };

    set((state) => ({
      suggestions: [newSuggestion, ...state.suggestions].slice(0, 50), // Keep max 50
    }));
  },

  removeSuggestion: (id) =>
    set((state) => ({
      suggestions: state.suggestions.filter((s) => s.id !== id),
    })),

  clearSuggestions: () => set({ suggestions: [] }),

  getSuggestionsForMode: (mode) => {
    return get().suggestions.filter((s) => s.mode === mode);
  },
}));
