import type { SearchModel } from "./search-model";

export type Lookup = (query: string) => Promise<string[]>;

export async function search(
  model: SearchModel,
  lookup: Lookup,
  query: string,
): Promise<void> {
  model.query = query;
  model.loading = true;
  model.error = null;
  try {
    model.results = await lookup(query);
  } catch (error: unknown) {
    model.error = error instanceof Error ? error.message : "Search failed";
  } finally {
    model.loading = false;
  }
}
