/**
 * Fake portal data for the login and admin screens. No network calls.
 * TODO(owner): replace this module with real /portal calls once the portal backend and
 * the auth design are approved. Keep the PortalApi interface so the screens do not change.
 */

export interface DayCount {
  day: string;
  questions: number;
}

export interface PortalStats {
  days: DayCount[];
  totalQuestions: number;
  noAnswerCount: number;
  helpfulCount: number;
  notHelpfulCount: number;
}

export interface UnansweredItem {
  id: string;
  question: string;
  date: string;
  times: number;
}

export interface FeedbackItem {
  id: string;
  helpful: boolean;
  question: string;
  date: string;
}

export interface IndexedDocument {
  id: string;
  name: string;
  category: string;
  chunks: number;
  updated: string;
  status: "indexed" | "pending";
}

export interface ReindexResult {
  documents: number;
  chunks: number;
}

export interface PortalApi {
  getStats(): Promise<PortalStats>;
  getUnanswered(): Promise<UnansweredItem[]>;
  getFeedback(): Promise<FeedbackItem[]>;
  listDocuments(): Promise<IndexedDocument[]>;
  uploadDocument(file: { name: string }): Promise<IndexedDocument>;
  reindex(onProgress: (percent: number) => void): Promise<ReindexResult>;
}

const wait = (ms: number) => new Promise((resolve) => setTimeout(resolve, ms));

const DAILY = [34, 41, 38, 52, 47, 18, 12, 44, 58, 61, 49, 53, 22, 15];

function buildStats(): PortalStats {
  const days = DAILY.map((questions, index) => ({
    day: `D-${DAILY.length - 1 - index}`,
    questions,
  }));
  const totalQuestions = DAILY.reduce((sum, value) => sum + value, 0);
  return { days, totalQuestions, noAnswerCount: 46, helpfulCount: 118, notHelpfulCount: 21 };
}

const UNANSWERED: UnansweredItem[] = [
  { id: "u1", question: "Can I transfer a scholarship to the next semester?", date: "2026-12-09", times: 4 },
  { id: "u2", question: "Where is the dormitory office open on weekends?", date: "2026-12-08", times: 3 },
  { id: "u3", question: "ขอใบรับรองสถานะนักศึกษาภาษาอังกฤษต้องทำอย่างไร", date: "2026-12-08", times: 3 },
  { id: "u4", question: "Is there a late fee for the student club registration?", date: "2026-12-06", times: 2 },
  { id: "u5", question: "กองทุนกู้ยืมเพื่อการศึกษาต้องยื่นกี่ครั้งต่อปี", date: "2026-12-05", times: 1 },
];

const FEEDBACK: FeedbackItem[] = [
  { id: "f1", helpful: false, question: "When is the last day to drop a course?", date: "2026-12-10" },
  { id: "f2", helpful: true, question: "ค่าเล่าเรียนภาคฤดูร้อนชำระถึงวันไหน", date: "2026-12-10" },
  { id: "f3", helpful: true, question: "How do I apply for a scholarship?", date: "2026-12-09" },
  { id: "f4", helpful: false, question: "Which documents do I need for a leave of absence?", date: "2026-12-08" },
  { id: "f5", helpful: true, question: "ปฏิทินการศึกษาเทอม 2 เริ่มวันไหน", date: "2026-12-07" },
];

let documents: IndexedDocument[] = [
  { id: "d1", name: "academic_calendar_2569.json", category: "academic_calendar", chunks: 42, updated: "2026-11-20", status: "indexed" },
  { id: "d2", name: "tuition_fee_notice.json", category: "fees", chunks: 118, updated: "2026-11-18", status: "indexed" },
  { id: "d3", name: "registration_guide.json", category: "registration", chunks: 96, updated: "2026-11-02", status: "indexed" },
  { id: "d4", name: "scholarship_recruitment.json", category: "scholarship", chunks: 154, updated: "2026-10-29", status: "indexed" },
  { id: "d5", name: "academic_rules.json", category: "academic_rules", chunks: 203, updated: "2026-10-15", status: "indexed" },
];

export const mockPortalApi: PortalApi = {
  async getStats() {
    await wait(250);
    return buildStats();
  },
  async getUnanswered() {
    await wait(250);
    return UNANSWERED;
  },
  async getFeedback() {
    await wait(250);
    return FEEDBACK;
  },
  async listDocuments() {
    await wait(200);
    return documents;
  },
  async uploadDocument(file) {
    await wait(400);
    const added: IndexedDocument = {
      id: `d${documents.length + 1}`,
      name: file.name,
      category: "uploaded",
      chunks: 0,
      updated: "2026-12-11",
      status: "pending",
    };
    documents = [added, ...documents];
    return added;
  },
  async reindex(onProgress) {
    for (let percent = 10; percent <= 100; percent += 30) {
      await wait(300);
      onProgress(Math.min(percent, 100));
    }
    documents = documents.map((doc) =>
      doc.status === "pending" ? { ...doc, status: "indexed" as const, chunks: 60 } : doc
    );
    return {
      documents: documents.length,
      chunks: documents.reduce((sum, doc) => sum + doc.chunks, 0),
    };
  },
};

/** Test helper: restore the initial fake document list. */
export function resetMockDocuments() {
  documents = documents.filter((doc) => doc.category !== "uploaded");
}
