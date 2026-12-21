"use client";
import { Select } from "@/components/ui/select";
import { useState } from "react";
import { useRouter } from "next/navigation";
import { IconSearch } from "@tabler/icons-react";
import { Button } from "@/components/ui/button";
import { mediaTypes } from "@/features/catalog/query/filters";
import type { DiscoveryFormProps } from "../interfaces/component-props";
import type { ProviderName } from "../interfaces/provider";
import { providerNames, validProviderType } from "../query/identity";
import { discoveryHref } from "../query/filters";
import styles from "./providers.module.css";
export function DiscoveryForm({ capabilities, filters }: DiscoveryFormProps) {
  const [provider, setProvider] = useState(filters.provider);
  const [type, setType] = useState(filters.type);
  const [artworkOnly, setArtworkOnly] = useState(filters.artworkOnly !== false);
  const [query, setQuery] = useState(filters.q);
  const [artist, setArtist] = useState(filters.artist ?? "");
  const router = useRouter();
  const cap = capabilities.find(x => x.name === provider)!;
  const types = cap.supportedTypes.filter(t => validProviderType(provider, t));
  return <form className={styles.form} role="search" aria-label="Provider search" onSubmit={event => {
    event.preventDefault();
    router.push(discoveryHref({ q: query.trim(), provider, type, page: 1, ...(provider === "musicbrainz" ? { artworkOnly, ...(artist.trim() ? { artist: artist.trim() } : {}) } : {}) }));
  }}>
    <div className={`${styles.search} ${provider === "musicbrainz" ? styles.musicSearch : ""}`}>
      {provider === "musicbrainz" && <div className={styles.musicField}><label htmlFor="discovery-artist">Artist</label><input id="discovery-artist" name="artist" type="search" maxLength={200} value={artist} onChange={event => setArtist(event.target.value)} placeholder="e.g. Pink Floyd" aria-describedby="music-search-help" /></div>}
      <div className={styles.musicField}><label htmlFor="discovery-title">Title</label><input id="discovery-title" name="q" type="search" required={provider !== "musicbrainz" || !artist.trim()} maxLength={200} value={query} onChange={event => setQuery(event.target.value)} placeholder={provider === "musicbrainz" ? type === "song" ? "e.g. Time" : "e.g. The Dark Side of the Moon" : "Search beyond the local catalog"} aria-describedby={provider === "musicbrainz" ? "music-search-help" : undefined} /></div>
    </div>
    <div><label htmlFor="discovery-provider">Provider</label><Select id="discovery-provider" value={provider} onChange={event => {
      const next = event.target.value as ProviderName; setProvider(next);
      const nextTypes = capabilities.find(x => x.name === next)!.supportedTypes.filter(t => validProviderType(next, t));
      if (!nextTypes.includes(type)) setType(nextTypes[0]);
    }}>{Object.keys(providerNames).map(name => { const option = capabilities.find(x => x.name === name); return <option key={name} value={name} disabled={!option?.enabled}>{providerNames[name as ProviderName]}{!option?.enabled ? " (unavailable)" : ""}</option>; })}</Select></div>
    <div><label htmlFor="discovery-type">Media type</label><Select id="discovery-type" value={type} onChange={event => setType(event.target.value as typeof type)}>{types.map(t => <option key={t} value={t}>{mediaTypes[t]}</option>)}</Select></div>
    <Button type="submit"><IconSearch size={18} aria-hidden="true" />Search providers</Button>
    {provider === "musicbrainz" && <p id="music-search-help" className={styles.searchHelp}>Enter an artist, a title, or both to narrow your results.</p>}
    {provider === "musicbrainz" && <label className={styles.artworkOption}><input type="checkbox" checked={artworkOnly} onChange={event => setArtworkOnly(event.target.checked)} />Only show results with artwork</label>}
  </form>;
}
