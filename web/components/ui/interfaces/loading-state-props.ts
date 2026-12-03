export type SkeletonLayout = "recent" | "catalog" | "discovery" | "detail" | "library" | "list" | "feed" | "profile" | "history";
export interface LoadingStateProps {
  label?: string;
  layout?: SkeletonLayout;
}
