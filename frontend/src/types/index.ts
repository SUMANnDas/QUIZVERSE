export type UserRole = "user" | "admin";
export type UserStatus = "active" | "suspended" | "pending_verification";

export interface User {
  id: string;
  full_name: string;
  email: string;
  role: UserRole;
  status: UserStatus;
  email_verified: boolean;
  bio?: string | null;
  organization?: string | null;
  preferred_difficulty: string;
  created_at: string;
  last_login_at?: string | null;
}

export interface AuthTokenResponse {
  access_token: string;
  refresh_token: string;
  token_type: string;
  expires_in: number;
  csrf_token: string;
  user: User;
}

export interface RegisterResponse {
  message: string;
  email: string;
  requires_verification: boolean;
  dev_verification_token?: string | null;
}

export interface QuestionOption {
  id: string;
  text: string;
}

export interface QuestionPublic {
  question_id: string;
  statement: string;
  category: "general_knowledge" | "iq_reasoning";
  subcategory: string;
  difficulty: string;
  question_type:
    | "single_choice"
    | "multiple_select"
    | "true_false"
    | "numerical"
    | "sequence"
    | "image_based"
    | "logical_puzzle";
  options: QuestionOption[];
  time_recommendation_sec: number;
  image_data_url?: string | null;
  tags: string[];
}

export interface QuestionAdmin extends Omit<QuestionPublic, "question_id"> {
  id: string;
  correct_answer: string | number | string[];
  numerical_tolerance: number;
  explanation: string;
  source: string;
  validation_status: "verified" | "pending_review" | "rejected";
  is_seed: boolean;
  is_active: boolean;
  created_at: string;
}

export interface ProctoringPolicy {
  enabled: boolean;
  webcam_required: boolean;
  require_camera_presence?: boolean;
  audio_monitoring_required?: boolean;
  max_audio_warnings?: number;
  desktop_only: boolean;
  fullscreen_required: boolean;
  auto_submit_on_tab_switch?: boolean;
  max_camera_warnings?: number;
  max_tab_switches: number;
  max_fullscreen_exits: number;
  auto_submit_on_high_risk: boolean;
  high_risk_threshold: number;
}

export interface Assessment {
  id: string;
  title: string;
  slug: string;
  description: string;
  category: "general_knowledge" | "iq_reasoning" | "personality";
  subcategories: string[];
  personality_type?: string | null;
  default_difficulty: string;
  question_count: number;
  duration_minutes: number;
  adaptive_enabled: boolean;
  difficulty_distribution: { easy: number; medium: number; hard: number };
  show_explanations_on_submit: boolean;
  allow_resume: boolean;
  proctoring_policy: ProctoringPolicy;
  available_from?: string | null;
  available_until?: string | null;
  is_active: boolean;
}

export interface AnswerRecordState {
  question_id: string;
  selected_answer?: string | number | string[] | null;
  marked_for_review: boolean;
  time_spent_sec: number;
  saved_at?: string | null;
}

export interface SaveAnswerResponse {
  saved: boolean;
  saved_at: string;
  remaining_seconds: number;
  adaptive_next_question?: QuestionPublic | null;
  current_difficulty: string;
}

export interface ExamSessionState {
  session_id: string;
  assessment_title: string;
  category: string;
  subcategory?: string | null;
  exam_mode: string;
  status: string;
  started_at: string;
  expires_at: string;
  remaining_seconds: number;
  total_questions: number;
  current_difficulty: string;
  proctoring_session_id?: string | null;
  proctoring_policy: ProctoringPolicy;
  webcam_enabled?: boolean;
  mic_enabled?: boolean;
  camera_locked?: boolean;
  camera_lock_reason?: string | null;
  audio_warning_count?: number;
  questions: QuestionPublic[];
  answers: Record<string, AnswerRecordState>;
}

export interface CategoryMetric {
  name: string;
  total: number;
  correct: number;
  accuracy_pct: number;
}

export interface QuestionBreakdownItem {
  question_id: string;
  statement: string;
  subcategory: string;
  difficulty: string;
  question_type: string;
  user_answer?: string | number | string[] | null;
  correct_answer?: string | number | string[] | null;
  is_correct: boolean;
  is_unanswered: boolean;
  explanation?: string | null;
  time_spent_sec: number;
}

export interface ExamResult {
  result_id: string;
  session_id: string;
  assessment_title: string;
  category: string;
  exam_mode: string;
  total_questions: number;
  correct_count: number;
  incorrect_count: number;
  unanswered_count: number;
  raw_score: number;
  max_score: number;
  weighted_score_pct: number;
  accuracy_pct: number;
  time_taken_sec: number;
  avg_time_per_question_sec: number;
  category_breakdown: CategoryMetric[];
  difficulty_breakdown: CategoryMetric[];
  strengths: string[];
  weaknesses: string[];
  improvement_suggestions: string[];
  review_status: "approved" | "flagged" | "under_review" | "invalidated";
  submit_reason?: string | null;
  proctoring_risk_score: number;
  proctoring_risk_level: string;
  show_explanations: boolean;
  question_breakdown: QuestionBreakdownItem[];
  submitted_at: string;
}

export interface PersonalityTypeMeta {
  slug: string;
  title: string;
  description: string;
  dimensions: string[];
  item_count: number;
  disclaimer: string;
}

export interface PersonalitySession {
  session_id: string;
  assessment_type: string;
  title: string;
  description: string;
  disclaimer: string;
  status: string;
  scale_points?: 5 | 7;
  items: { item_id: string; statement: string; trait: string; assessment_type: string }[];
  responses: Record<string, number>;
  context_tags?: Record<string, string>;
  flagged_items?: string[];
  started_at: string;
}

export interface SharePublicPreview {
  share_code: string;
  title: string;
  description: string;
  target_kind: "assessment_template" | "custom_exam" | "question_set" | "personality";
  creator_name: string;
  assessment_id?: string | null;
  personality_type?: string | null;
  scale_points: number;
  category: "general_knowledge" | "iq_reasoning" | "personality";
  subcategory?: string | null;
  subcategories: string[];
  difficulty: string;
  question_count: number;
  duration_minutes: number;
  exam_mode: "standard" | "adaptive" | "practice";
  proctoring_policy: ProctoringPolicy;
  attempts_count: number;
  max_attempts?: number | null;
  expires_at?: string | null;
  is_active: boolean;
  created_at: string;
  preview_topics: string[];
}

export interface ShareRecord extends SharePublicPreview {
  id: string;
  created_by: string;
  share_path: string;
  share_url: string;
}

export interface SharePickerQuestion {
  id: string;
  statement: string;
  category: string;
  subcategory: string;
  difficulty: string;
  question_type: string;
}

export interface PersonalityProfile {
  profile_id: string;
  session_id: string;
  assessment_type: string;
  title: string;
  overall_summary: string;
  trait_scores: { trait: string; score: number; band: "Low" | "Moderate" | "High"; interpretation: string }[];
  strength_indicators: string[];
  development_areas: string[];
  work_environment_preferences: string[];
  communication_tendencies: string[];
  disclaimer: string;
  created_at: string;
}

export interface ProctoringEventItem {
  id: string;
  exam_session_id: string;
  proctoring_session_id: string;
  event_type: string;
  source: "browser" | "computer_vision" | "system";
  severity: "low" | "medium" | "high";
  risk_points: number;
  details: Record<string, unknown>;
  timestamp: string;
}

export interface ProctoringSessionItem {
  id: string;
  exam_session_id: string;
  user_id: string;
  user_email?: string;
  user_name?: string;
  assessment_title?: string;
  status: string;
  camera_connected: boolean;
  face_status: string;
  faces_detected: number;
  head_pose: string;
  gaze_status: string;
  device_alerts: number;
  browser_violations: number;
  risk_score: number;
  risk_level: "normal" | "low" | "moderate" | "high";
  review_status: "pending" | "approved" | "flagged" | "invalidated";
  admin_notes?: string | null;
  latest_events: ProctoringEventItem[];
  updated_at: string;
}

export interface CatalogMetadata {
  general_knowledge_subcategories: string[];
  iq_reasoning_subcategories: string[];
  difficulty_levels: string[];
  personality_assessments: PersonalityTypeMeta[];
}
