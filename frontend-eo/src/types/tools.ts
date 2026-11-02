/** Espelha `apps.content.models.SavedPost`/`SavedPostSerializer`. */
export interface SavedPost {
  id: string;
  user: string;
  article_slug: string;
  article_title: string;
  article_image_url: string | null;
  saved_at: string;
}
