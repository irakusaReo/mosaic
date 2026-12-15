import { useFacts } from "../api/hooks";
import { QueryView } from "../components/data/States";
import type { RouteDef } from "../routes";
import { PageHeader } from "../components/PageHeader";

export function About({ route }: { route: RouteDef }) {
  const facts = useFacts();
  return (
    <section className="page" aria-labelledby="page-title">
      <PageHeader route={route} />

      <section className="block" aria-labelledby="method-title">
        <h2 id="method-title">Method</h2>
        <ol className="steps-list">
          <li>A synthetic world is generated: synthetic phone lines (SIMs) moving between areas, with network and payment activity. No real customer data is used.</li>
          <li>
            The synthetic world is sized to public figures: Safaricom's reported Kenya one-month active customers and M-PESA customers <cite data-source="F-19">[F-19]</cite>, spread
            across counties by the KNBS county population projections <cite data-source="F-20">[F-20]</cite> <cite data-source="F-21">[F-21]</cite>. Each synthetic line stands for a fixed
            number of real lines, so published counts are shown as estimated phone lines (scaled estimate), with the margin of error scaled the same way.
          </li>
          <li>Small areas are merged with a neighbour until they reach a minimum expected population, before any noise is added.</li>
          <li>Each weekly or monthly table is published once, with calibrated noise from OpenDP. Every release is charged to a privacy budget with an annual cap per dataset.</li>
          <li>Releases, downloads and checks are written to a signed, hash-chained audit log that anyone can verify.</li>
          <li>Everything on screen is read from those published files. There is no way to query the underlying synthetic records.</li>
        </ol>
        <p>
          Post-processing a differentially private output cannot weaken its guarantee <cite data-source="F-12">[F-12]</cite>, so maps, charts and reports built from releases add no
          privacy cost.
        </p>
      </section>

      <section className="block" aria-labelledby="facts-title">
        <h2 id="facts-title">Verified facts</h2>
        <p>These are the only real-world facts this demo states. Each one is cited by its ID.</p>
        <QueryView query={facts} what="the verified facts">
          {(f) => (
            <>
              {f.last_verified ? (
                <p className="muted">
                  Last verified: <time>{f.last_verified}</time>
                </p>
              ) : null}
              <dl className="facts">
                {f.facts.map((fact) => (
                  <div key={fact.id} className="fact" data-source={fact.id}>
                    <dt>
                      <cite>{fact.id}</cite>
                    </dt>
                    <dd>
                      {fact.fact} <span className="muted">Source: {fact.source}.</span>
                    </dd>
                  </div>
                ))}
              </dl>
            </>
          )}
        </QueryView>
      </section>

      <section className="block" aria-labelledby="limits-title">
        <h2 id="limits-title">Limitations</h2>
        <ul>
          <li>All Mosaic numbers are synthetic. They show how the method behaves, not what is happening in Kenya.</li>
          <li>Counts are estimated phone lines (scaled estimate) built from synthetic data, not real counts and not people: one person may have several lines or none.</li>
          <li>Differential privacy bounds the risk of learning about any one phone line; it does not remove it. Risk grows as more releases are published, which is why budgets are capped.</li>
          <li>Network KPIs are not differentially private and carry no privacy guarantee of their own.</li>
          <li>Privacy settings are demo values chosen to show useful detail. Real values would be set through the DPIA and the advisory board.</li>
        </ul>
      </section>

      <section className="block" aria-labelledby="credits-title">
        <h2 id="credits-title">Credits</h2>
        <ul>
          <li>
            County and sub-county boundaries: geoBoundaries gbOpen KEN ADM1/ADM2, licensed <span data-source="F-17">CC BY 4.0</span>, listed on HDX <cite data-source="F-17">[F-17]</cite>.
          </li>
          <li>
            Basemap: <a href="https://openfreemap.org/">OpenFreeMap</a>, © <a href="https://www.openmaptiles.org/">OpenMapTiles</a>, data from{" "}
            <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors.
          </li>
          <li>Map rendering: MapLibre GL JS. Differential privacy: OpenDP.</li>
        </ul>
      </section>
    </section>
  );
}
