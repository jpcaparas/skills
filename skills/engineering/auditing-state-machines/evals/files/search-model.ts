export interface SearchModel {
  query: string;
  results: string[];
  loading: boolean;
  error: string | null;
}

export function createSearchModel(): SearchModel {
  return { query: "", results: [], loading: false, error: null };
}

export function cancelSearch(model: SearchModel): void {
  model.query = "";
  model.results = [];
  model.loading = false;
  model.error = null;
}
