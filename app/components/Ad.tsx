import type { AdView } from "../api";

export function Ad({ ad }: { ad: AdView }) {
  return (
    <article className="card">
      {ad.needs_approval && <span className="badge">Approval needed</span>}
      {ad.image && (
        <figure>
          <img src={`/api/image?name=${encodeURIComponent(ad.image)}`} alt={ad.caption ?? ""} />
          {ad.caption && <figcaption>{ad.caption}</figcaption>}
        </figure>
      )}
      <h4>{ad.title}</h4>
      {ad.body.split("\n\n").map((p, i) => <p key={i} className="body">{p}</p>)}
      {ad.cta_url && <p><a href={ad.cta_url} target="_blank" rel="noreferrer"><b>{ad.cta_text} →</b></a></p>}
    </article>
  );
}
