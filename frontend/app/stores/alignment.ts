import { create } from 'zustand';

export interface AlignmentAnchor {
  pdf_para_id: string;
  tex_para_id: string;
  pdf_text: string;
  tex_text: string;
  similarity: number;
  pdf_bbox?: { page: number; x0: number; y0: number; x1: number; y1: number };
}

interface AlignmentStore {
  anchors: AlignmentAnchor[];
  highlightedPdfPara: string | null;
  highlightedTexPara: string | null;
  threshold: number;
  setAnchors: (anchors: AlignmentAnchor[]) => void;
  setHighlightedPdfPara: (paraId: string | null) => void;
  setHighlightedTexPara: (paraId: string | null) => void;
  setThreshold: (threshold: number) => void;
  findTexParaByPdfPara: (pdfParaId: string) => AlignmentAnchor | null;
  findPdfParaByTexPara: (texParaId: string) => AlignmentAnchor | null;
}

export const useAlignment = create<AlignmentStore>((set, get) => ({
  anchors: [],
  highlightedPdfPara: null,
  highlightedTexPara: null,
  threshold: 70,

  setAnchors: (anchors) => set({ anchors }),

  setHighlightedPdfPara: (paraId) => {
    set({ highlightedPdfPara: paraId });
    // Auto-highlight corresponding tex para
    if (paraId) {
      const anchor = get().findTexParaByPdfPara(paraId);
      if (anchor) {
        set({ highlightedTexPara: anchor.tex_para_id });
      }
    } else {
      set({ highlightedTexPara: null });
    }
  },

  setHighlightedTexPara: (paraId) => {
    set({ highlightedTexPara: paraId });
    // Auto-highlight corresponding pdf para
    if (paraId) {
      const anchor = get().findPdfParaByTexPara(paraId);
      if (anchor) {
        set({ highlightedPdfPara: anchor.pdf_para_id });
      }
    } else {
      set({ highlightedPdfPara: null });
    }
  },

  setThreshold: (threshold) => set({ threshold }),

  findTexParaByPdfPara: (pdfParaId) => {
    return get().anchors.find((a) => a.pdf_para_id === pdfParaId) || null;
  },

  findPdfParaByTexPara: (texParaId) => {
    return get().anchors.find((a) => a.tex_para_id === texParaId) || null;
  },
}));
