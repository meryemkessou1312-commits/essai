# solar_exposure.py
import json
import tempfile
import numpy as np
import rasterio
from rasterio.mask import mask
from shapely.geometry import shape, mapping

from pywps import Process, ComplexInput, ComplexOutput, Format
from pywps.app.Common import Metadata

# ✅ CHEMIN MNT CORRIGÉ
MNT_PATH = r"C:\Users\hp\OneDrive\Bureau\profiltopo\data\finale_optimized.tif"

class SolarExposure(Process):
    def __init__(self):
        inputs = [
            ComplexInput(
                'line',
                'Ligne de profil (GeoJSON)',
                supported_formats=[Format('application/vnd.geo+json')],
            )
        ]

        outputs = [
            ComplexOutput(
                'result',
                'Statistiques d’exposition solaire',
                supported_formats=[Format('application/json')]
            )
        ]

        super(SolarExposure, self).__init__(
            self._handler,
            identifier='solar_exposure',
            version='1.0.0',
            title='Exposition solaire et orientation dominante',
            abstract='Calcule la pente, l’orientation dominante et l’exposition solaire autour de la ligne.',
            metadata=[Metadata('Topographie'), Metadata('Exposition solaire')],
            inputs=inputs,
            outputs=outputs
        )

    def _handler(self, request, response):
        # 1) Récupérer la géométrie
        line_geojson = json.loads(request.inputs['line'][0].data)
        line_geom = shape(line_geojson)

        # 2) Buffer autour de la ligne (par ex. 200 m)
        buffer_geom = line_geom.buffer(0.002)

        with rasterio.open(MNT_PATH) as src:
            out_image, out_transform = mask(src, [mapping(buffer_geom)], crop=True)
            mnt = out_image[0].astype('float32')
            nodata = src.nodata
            if nodata is not None:
                mnt[mnt == nodata] = np.nan

        # 3) Calcul pente & orientation
        gy, gx = np.gradient(mnt)
        slope_rad = np.arctan(np.sqrt(gx**2 + gy**2))
        slope_deg = np.degrees(slope_rad)

        aspect_rad = np.arctan2(-gx, gy)
        aspect_deg = np.degrees(aspect_rad)
        aspect_deg = np.where(aspect_deg < 0, 90.0 - aspect_deg, 450.0 - aspect_deg)
        aspect_deg = np.mod(aspect_deg, 360.0)

        # Masque NaN
        mask_valid = ~np.isnan(mnt)
        slope_vals = slope_deg[mask_valid]
        aspect_vals = aspect_deg[mask_valid]

        def classify_aspect(a):
            if (a >= 337.5) or (a < 22.5):   return "Nord"
            if a < 67.5:  return "Nord-Est"
            if a < 112.5: return "Est"
            if a < 157.5: return "Sud-Est"
            if a < 202.5: return "Sud"
            if a < 247.5: return "Sud-Ouest"
            if a < 292.5: return "Ouest"
            return "Nord-Ouest"

        classes = np.vectorize(classify_aspect)(aspect_vals)
        unique, counts = np.unique(classes, return_counts=True)
        total = counts.sum()

        hist = [
            {
                "orientation": u,
                "pixels": int(c),
                "pct": float(round(c * 100.0 / total, 1))
            }
            for u, c in zip(unique, counts)
        ]

        dominant = max(hist, key=lambda x: x["pct"])["orientation"]

        sun_oriented = [c for c in hist if c["orientation"] in ["Sud", "Sud-Est", "Sud-Ouest"]]
        sun_pct = sum(c["pct"] for c in sun_oriented)

        result = {
            "slope_mean_deg": float(np.nanmean(slope_vals)),
            "slope_max_deg": float(np.nanmax(slope_vals)),
            "dominant_orientation": dominant,
            "sun_exposed_pct": float(round(sun_pct, 1)),
            "histogram": hist
        }

        response.outputs['result'].data = json.dumps(result)
        response.outputs['result'].uom = 'none'
        return response
