import unittest
from chimster.fallout66_checkpoints import (
    SPAN, intervals, crossing_events, local_xy, region_at, boundary_clearance_game_m,
)

class CheckpointTests(unittest.TestCase):
    def test_negative_region_and_coordinates(self):
        p=(-.5*SPAN,.5*SPAN)
        self.assertEqual(region_at(p),(-1,0))
        self.assertEqual(local_xy((-1,0),p),(0.,0.))
        self.assertAlmostEqual(boundary_clearance_game_m((-1,0),p),SPAN/40)

    def test_crossing_at_vertex(self):
        line=[(-1000.,1000.),(0.,1000.),(1000.,1000.)]
        cp=crossing_events([line])
        self.assertEqual(len(cp),1)
        a,b,c,p,q=cp[0]
        self.assertEqual((a,b),((-1,0),(0,0)))
        self.assertEqual(c,(0.,1000.))
        self.assertEqual(region_at(p),a)
        self.assertEqual(region_at(q),b)
        self.assertAlmostEqual(p[0],-600.)
        self.assertAlmostEqual(q[0],600.)

    def test_corner_does_not_skip_intermediate_region(self):
        # A non-corner diagonal crosses the x and y boundaries separately.
        line=[(-100.,-200.),(300.,200.)]
        cp=crossing_events([line])
        self.assertEqual(len(cp),2)
        pairs={v[:2] for v in cp}
        self.assertEqual(pairs,{((-1,-1),(0,-1)),((0,-1),(0,0))})

    def test_exact_corner_is_direct_diagonal(self):
        cp=crossing_events([[(-1000.,-1000.),(1000.,1000.)]])
        self.assertEqual(len(cp),1)
        self.assertEqual(cp[0][:2],((-1,-1),(0,0)))
        self.assertTrue(all(boundary_clearance_game_m(r,p)>0 for r,p in zip(cp[0][:2],cp[0][3:])))

    def test_approach_extends_over_multiple_source_segments(self):
        line=[(-900.,1000.),(-20.,1000.),(0.,1000.),(20.,1000.),(900.,1000.)]
        a,b,c,p,q=crossing_events([line])[0]
        self.assertAlmostEqual(p[0],-600.)
        self.assertAlmostEqual(q[0],600.)
        self.assertEqual((region_at(p),region_at(q)),(a,b))

    def test_nearby_alternate_alignments_cluster(self):
        near=[(-1000.,1000.),(1000.,1000.)]
        alternate=[(-1000.,1050.),(1000.,1050.)]
        distant=[(-1000.,2000.),(1000.,2000.)]
        self.assertEqual(len(crossing_events([near,alternate,distant])),2)
        self.assertEqual(crossing_events([near,alternate,distant]),crossing_events([distant,alternate,near]))

    def test_never_invent_missing_polyline_connection(self):
        self.assertEqual(crossing_events([[(-100.,1000.),(-1.,1000.)],[(1.,1000.),(100.,1000.)]]),[])

    def test_staging_against_native_land(self):
        try:
            from osgeo import gdal, osr
            from pyproj import Transformer
            import numpy as np
        except ImportError:
            self.skipTest("optional geospatial stack")
        from pathlib import Path
        from tempfile import TemporaryDirectory
        import hashlib, json
        from chimster.fallout66_terrain import build_esm
        from chimster.fallout66_checkpoints import build
        with TemporaryDirectory() as d:
            p=Path(d);dem=p/'fixture.tif';esm=p/'fixture.esm';route=p/'route.geojson'
            ds=gdal.GetDriverByName('GTiff').Create(str(dem),120,100,1,gdal.GDT_Float32)
            ds.SetGeoTransform((-30000,500,0,30000,0,-500))
            s=osr.SpatialReference();s.ImportFromEPSG(5070);ds.SetProjection(s.ExportToWkt())
            ds.GetRasterBand(1).WriteArray(np.full((100,120),100,dtype=np.float32));ds=None
            t=Transformer.from_crs(5070,4326,always_xy=True)
            route.write_text(json.dumps({'features':[{'geometry':{'type':'LineString','coordinates':[t.transform(-900,600),t.transform(900,600)]}}]}))
            plugin=build_esm({(-1,0):[(-1,0)],(0,0):[(0,0)]},dem,esm)
            m={'plugin':plugin,'source_route_sha256':hashlib.sha256(route.read_bytes()).hexdigest(),
               'source_dem_sha256':hashlib.sha256(dem.read_bytes()).hexdigest(),
               'route_crossings':[[[-1,0],[0,0]]]}
            result=build(route,m,esm,dem)
            self.assertEqual(result['checkpoint_count'],1)
            self.assertEqual(result['connected_components'],[2])
            self.assertEqual(result['missing_manifest_pairs'],[])
            cp=result['checkpoints'][0]
            self.assertEqual(cp['links'],[{'from':cp['endpoints'][0]['id'],'to':cp['endpoints'][1]['id']},
                                        {'from':cp['endpoints'][1]['id'],'to':cp['endpoints'][0]['id']}])
            self.assertEqual([p['sampled_ground_z_game_units'] for p in cp['endpoints']],[704.,704.])
            self.assertEqual(cp['terrain_class'],'low_relief')
            self.assertFalse(cp['needs_approach_authoring'])
            self.assertNotEqual(cp['endpoints'][0]['prototype_cell_form_id'],cp['endpoints'][1]['prototype_cell_form_id'])
            route.write_text('{}')
            with self.assertRaisesRegex(ValueError,'route source differs'):
                build(route,m,esm,dem)
