import { useCounties } from "../api/hooks";
import { CountyMap } from "../components/map/CountyMap";
import type { RouteDef } from "../routes";
import { RouteStub } from "./RouteStub";

export function MapStub({ route }: { route: RouteDef }) {
  const counties = useCounties();
  return (
    <RouteStub route={route}>
      {counties.data ? (
        <CountyMap counties={counties.data} label="Map of Kenya's counties (boundaries only)" />
      ) : counties.isError ? (
        <p role="alert">County boundaries could not be loaded.</p>
      ) : (
        <div className="map map--loading" aria-busy="true">Loading boundaries…</div>
      )}
    </RouteStub>
  );
}
