export interface PwaContextValue {
  installed: boolean;
  canPrompt: boolean;
  installing: boolean;
  install(): Promise<void>;
}
