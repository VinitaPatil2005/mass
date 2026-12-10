export interface Project {
  id: string;
  name: string;
  user_requirement: string;
  status: string;
  current_stage?: string;
  iteration_count: number;
  created_at: string;
}
export interface Requirement {
  id: string;
  project_name: string;
  functional_requirements: string[];
  user_stories: string[];
  ambiguities: string[];
}
export interface HealthResponse {
  status: string;
  database: string;
  ollama: { status: string; base_url: string; configured_model: string; models: string[] };
}

export interface WorkspaceProject {
  task_id: string;
  title: string;
  prompt: string | null;
  status: string;
  active: boolean;
  file_count: number;
  size_bytes: number;
  created_at: string;
  updated_at: string;
}

export interface WorkspaceProjectList {
  projects: WorkspaceProject[];
  workspace_root: string;
}
