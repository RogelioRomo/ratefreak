import { providerIdentity } from "../query/identity";

export function DiscogsAttribution({ id }: { id?: string | null }) {
  const identity = id ? providerIdentity("discogs", "album", id) : null;
  return identity ? <p><a href={`https://www.discogs.com/master/${identity.externalId}`} target="_blank" rel="noopener noreferrer">Data provided by Discogs.</a></p> : null;
}
