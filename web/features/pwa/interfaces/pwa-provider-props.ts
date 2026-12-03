import type { ChildrenProps } from "@/shared/interfaces/children-props";

export interface PwaProviderProps extends ChildrenProps {
  reload?: () => void;
}
