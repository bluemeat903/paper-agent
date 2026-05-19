import { create } from 'zustand';
import { persist } from 'zustand/middleware';

export interface UploadedDoc {
  upload_id: string;
  title: string;
  abstract: string;
  word_count: number;
  file_url: string;
  file_name: string;
  created_at: string;
  score?: {
    weighted_total: number;
    recommendation: string;
  };
}

interface DocumentsStore {
  documents: UploadedDoc[];
  selectedDocId: string | null;
  addDocument: (doc: UploadedDoc) => void;
  removeDocument: (upload_id: string) => void;
  selectDocument: (upload_id: string | null) => void;
  getDocument: (upload_id: string) => UploadedDoc | undefined;
  clearDocuments: () => void;
  updateDocumentScore: (upload_id: string, score: { weighted_total: number; recommendation: string }) => void;
}

export const useDocuments = create<DocumentsStore>()(
  persist(
    (set, get) => ({
      documents: [],
      selectedDocId: null,

      addDocument: (doc) => {
        const exists = get().documents.find(d => d.upload_id === doc.upload_id);
        if (exists) {
          // Update existing document
          set({
            documents: get().documents.map(d =>
              d.upload_id === doc.upload_id ? { ...d, ...doc } : d
            ),
          });
        } else {
          // Add new document to the beginning
          set({
            documents: [doc, ...get().documents],
            selectedDocId: doc.upload_id,
          });
        }
      },

      removeDocument: (upload_id) => {
        set({
          documents: get().documents.filter(d => d.upload_id !== upload_id),
          selectedDocId: get().selectedDocId === upload_id ? null : get().selectedDocId,
        });
      },

      selectDocument: (upload_id) => {
        set({ selectedDocId: upload_id });
      },

      getDocument: (upload_id) => {
        return get().documents.find(d => d.upload_id === upload_id);
      },

      clearDocuments: () => {
        set({
          documents: [],
          selectedDocId: null,
        });
      },

      updateDocumentScore: (upload_id, score) => {
        set({
          documents: get().documents.map(d =>
            d.upload_id === upload_id ? { ...d, score } : d
          ),
        });
      },
    }),
    {
      name: 'paper-agent-documents',
      // Only persist documents list, not selectedDocId
      partialize: (state) => ({
        documents: state.documents,
      }),
    }
  )
);
