export interface Paginated<T> {
  items: T[];
  total: number;
  page: number;
  pageSize: number;
}

export interface ApiErrorShape {
  message: string;
  status?: number;
  fieldErrors?: Record<string, string>;
}

export interface Activity {
  id: string;
  kind:
    | "tender_saved"
    | "tracking_updated"
    | "eligibility_checked"
    | "profile_updated"
    | "document_uploaded"
    | "document_deleted"
    | "dataset_imported"
    | "pdf_uploaded"
    | "requirements_reviewed"
    | "requirement_set_completed"
    | "user_status_changed"
    | "tender_updated";
  message: string;
  at: string;
}
