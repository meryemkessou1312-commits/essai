import json
import numpy as np
import rasterio
from shapely.geometry import shape, LineString
from pywps import Process, ComplexInput, ComplexOutput, Format
from pyproj import Geod
import logging, time

geod = Geod(ellps="WGS84")
LOGGER = logging.getLogger("PYWPS")

class ProfileProcess(Process):
    def __init__(self):
        inputs = [
            ComplexInput(
                'line',
                'Ligne GeoJSON',
                supported_formats=[Format('application/vnd.geo+json')]
            )
        ]

        outputs = [
            ComplexOutput(
                'profile',
                'JSON profil + statistiques',
                supported_formats=[Format('application/json')]
            )
        ]

        super(ProfileProcess, self).__init__(
            self._handler,
            identifier='profil_topo',
            title='Profil + statistiques',
            version='1.0.0',
            inputs=inputs,
            outputs=outputs
        )

    def _handler(self, request, response):
        t0 = time.time()

        geom_raw = request.inputs["line"][0].data
        geom = json.loads(geom_raw)
        line = shape(geom)

        mnt_path = r"C:\Users\hp\OneDrive\Bureau\profiltopo\data\finale_optimized.tif"

        # distance réelle cumulée
        coords = list(line.coords)
        distances = [0]
        dist_total = 0

        for i in range(len(coords)-1):
            lon1, lat1 = coords[i]
            lon2, lat2 = coords[i+1]
            _, _, d = geod.inv(lon1, lat1, lon2, lat2)
            dist_total += d
            distances.append(dist_total)

        # interpolation → 30 points
        N = 30
        dist_interp = np.linspace(0, dist_total, N)
        pts = [line.interpolate(d/dist_total, normalized=True).coords[0] for d in dist_interp]
        pts = np.array(pts)

        # extraction altitudes
        with rasterio.open(mnt_path) as src:
            elev = [z[0] for z in src.sample(pts)]

        # pente (dZ/dX)
        elev = np.array(elev)
        slopes = np.gradient(elev) / np.gradient(dist_interp)   # pente rad/m

        slopes_deg = np.degrees(np.arctan(slopes))  # pente en degrés

        # statistiques
        stats = {
            "distance_totale_m": float(dist_total),
            "alt_min": float(elev.min()),
            "alt_max": float(elev.max()),
            "alt_moy": float(elev.mean()),
            "denivele": float(elev.max() - elev.min()),
            "pente_moy_deg": float(slopes_deg.mean()),
            "pente_max_deg": float(slopes_deg.max())
        }

        # profil formaté
        profile = [
            {
                "distance": float(d),
                "x": float(x),
                "y": float(y),
                "elevation": float(z)
            }
            for (x, y), d, z in zip(pts, dist_interp, elev)
        ]

        response.outputs["profile"].data = json.dumps({
            "profile": profile,
            "stats": stats
        })

        return response
