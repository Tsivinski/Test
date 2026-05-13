/**
 * Common types for the application.
 */

export interface User {
  id: string;
  email?: string;
  telegram_id?: number;
  first_name?: string;
  last_name?: string;
  phone?: string;
  role: 'user' | 'vip' | 'admin';
  company_id: string;
  is_active: boolean;
  email_verified: boolean;
  created_at: string;
}

export interface Company {
  id: string;
  name: string;
  is_active: boolean;
  created_at: string;
}

export interface Document {
  document_id: string;
  user_id: string;
  company_id: string;
  file_name: string;
  file_path: string;
  file_size: number;
  mime_type: string;
  status: 'pending' | 'processing' | 'completed' | 'failed';
  authenticity_status?: 'authentic' | 'suspicious' | 'fake';
  primary_verdict?: string;
  authenticity_score?: number;
  bank_name?: string;
  extracted_amount?: number;
  check_date?: string;
  check_time?: string;
  check_number?: string;
  inn?: string;
  kpp?: string;
  extracted_data?: Record<string, any>;
  metadata_analysis?: Record<string, any>;
  thumbnail_path?: string;
  created_at: string;
  updated_at: string;
}

export interface AuthTokens {
  access_token: string;
  refresh_token: string;
  token_type: string;
}

export interface LoginCredentials {
  email?: string;
  telegram_id?: number;
  password?: string;
}

export interface RegisterData {
  email?: string;
  telegram_id?: number;
  password: string;
  first_name?: string;
  last_name?: string;
  company_name?: string;
}

export interface PaginatedResponse<T> {
  items: T[];
  total: number;
  page: number;
  limit: number;
  pages: number;
}

export interface ApiError {
  error_code: string;
  message: string;
  details?: any;
}

export interface DocumentFilter {
  status?: string;
  authenticity_status?: string;
  primary_verdict?: string;
  bank_name?: string;
  date_from?: string;
  date_to?: string;
  page?: number;
  limit?: number;
}

export interface Statistics {
  total_documents: number;
  authentic: number;
  suspicious: number;
  fake: number;
  processing: number;
  failed: number;
}

