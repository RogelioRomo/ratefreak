"use client";
import { useDemo } from "@/features/demo/demo-context";
import { Avatar } from "@/features/profiles/components/avatar";
import { ReportControl } from "@/features/reporting/components/report-control";
import { Connections } from "@/features/follows/components/connections";
import styles from "./profiles.module.css";
import { useProfile } from "../hooks/use-profile";
import { ApiError } from "@/shared/api/api-error";
import { MissingState } from "@/components/ui/missing-state";
import { RefreshStatus } from "@/components/ui/refresh-status";
import { LoadingState } from "@/components/ui/loading-state";
import { isRecoverableReadError } from "@/shared/api/is-recoverable-read-error";
import { ReadErrorState } from "@/components/ui/read-error-state";
import type { ProfileProps } from "../interfaces/profile";
export function ProfileScreen({ handle }: ProfileProps) {
  const demo = useDemo();
  const valid = /^[a-z0-9_]{3,30}$/i.test(handle);
  const profile = useProfile(handle);
  if (!valid || profile.error instanceof ApiError && profile.error.status === 404) return <MissingState title="Profile not found." description="This profile is missing or isn’t accessible to you." href="/" linkLabel="Go home" />;
  if (profile.isPending) return <LoadingState layout="profile" label="Loading profile…" />;
  if (!profile.data || (profile.isError && !isRecoverableReadError(profile.error))) return <ReadErrorState error={profile.error} title="Profile unavailable" description="We couldn’t load this profile. Check your connection and try again." onRetry={() => void profile.refetch()} />;
  return <>{profile.isError && <ReadErrorState error={profile.error} title="Profile unavailable" description="We couldn’t refresh this profile. Showing the previous version; your report draft is kept." onRetry={() => void profile.refetch()} />}<RefreshStatus active={profile.isFetching} label="Refreshing profile…" /><article className={styles.profile} aria-busy={profile.isFetching}><Avatar reference={profile.data.avatarUrl} size="large" /><h1>{profile.data.displayName}</h1><div className={styles.identity}><p>@{profile.data.handle}</p><p>Member since <time dateTime={profile.data.createdAt}>{profile.data.createdAt.slice(0, 10)}</time></p></div>{profile.data.bio && <p className={styles.bio}>{profile.data.bio}</p>}{profile.data.profileTextHidden ? <p>Profile text is currently unavailable.</p> : <ReportControl target={{type:"profile",id:profile.data.id,authorId:profile.data.id}} available/>}{!demo && <Connections userId={profile.data.id} handle={profile.data.handle} />}</article></>;
}
