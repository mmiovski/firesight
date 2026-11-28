"""Small pre-staged USGS 3DEP substitutions; no service exports or hole filling."""
from pathlib import Path
import math

import numpy as np
import rasterio
from rasterio.crs import CRS
from rasterio.transform import from_bounds
from rasterio.warp import reproject, Resampling, transform_bounds
from rasterio.windows import Window, from_bounds as window_from_bounds
from pyproj import Transformer

from .figlib_acquisition import file_hash

NODATA = -9999.0


def patch_grid(bounds_4326, size=65):
    """Reproduce the prior ArcGIS square-pixel/aspect-adjusted EPSG:3857 grid."""
    if size != 65 or len(bounds_4326) != 4:
        raise ValueError('Expected the existing 65x65 patch specification')
    west,south,east,north = bounds_4326
    if not all(math.isfinite(v) for v in bounds_4326) or not (-180<west<east<180 and -85<south<north<85):
        raise ValueError('Invalid geographic bounds')
    t = Transformer.from_crs(4326,3857,always_xy=True)
    left,bottom = t.transform(west,south); right,top = t.transform(east,north)
    side = max(right-left,top-bottom)
    cx,cy = (left+right)/2,(bottom+top)/2
    bounds = (cx-side/2,cy-side/2,cx+side/2,cy+side/2)
    return bounds,from_bounds(*bounds,size,size)


def tile_integrity(path, expected_sha256, arc_seconds):
    """Decode every source block with bounded RAM; preserve masks and source units."""
    if file_hash(path) != expected_sha256:
        raise ValueError('Source tile checksum changed')
    if arc_seconds not in (1/3,1):
        raise ValueError('Only the authorized 1/3 or 1 arc-second products are supported')
    pixels=valid_pixels=blocks=0; low=math.inf; high=-math.inf
    with rasterio.open(path) as src:
        if src.driver!='GTiff' or src.count!=1 or src.dtypes!=('float32',):
            raise ValueError('Expected single-band float32 DEM GeoTIFF')
        if src.crs is None or src.crs.to_epsg()!=4269:
            raise ValueError('Expected documented NAD83 geographic source CRS (EPSG:4269)')
        if src.transform.b or src.transform.d or src.transform.a<=0 or src.transform.e>=0:
            raise ValueError('Unexpected source raster orientation')
        expected=arc_seconds/3600
        if not np.allclose(src.res,(expected,expected),rtol=0,atol=1e-10):
            raise ValueError('Source resolution differs from selected 3DEP product')
        if src.scales!=(1.0,) or src.offsets!=(0.0,):
            raise ValueError('Undocumented elevation scaling')
        unit=src.units[0]
        if unit and unit.lower() not in ('m','meter','metre','meters','metres'):
            raise ValueError('Unexpected source elevation unit')
        for _,window in src.block_windows(1):
            a=src.read(1,window=window,masked=True)
            values=a.compressed()
            if values.size and (not np.isfinite(values).all() or values.min() < -500 or values.max() > 9000):
                raise ValueError('Source has nonfinite or unrealistic unmasked elevations')
            blocks+=1;pixels+=a.size;valid_pixels+=values.size
            if values.size:low=min(low,float(values.min()));high=max(high,float(values.max()))
        if not valid_pixels:raise ValueError('Source tile is entirely NoData')
        return {'sha256':expected_sha256,'bytes':Path(path).stat().st_size,'all_blocks_decoded':True,
                'block_count':blocks,'pixels':pixels,'valid_pixels':valid_pixels,'nodata_pixels':pixels-valid_pixels,
                'shape':[src.height,src.width],'crs':src.crs.to_string(),'native_arc_seconds':arc_seconds,
                'native_spacing_degrees':list(src.res),'bounds':list(src.bounds),'transform':list(src.transform),
                'nodata':src.nodata,'band_unit_as_stored':unit,'elevation_unit':'m (USGS CONUS product metadata)',
                'horizontal_datum':'NAD83','vertical_datum':'NAVD88 (USGS CONUS product metadata)',
                'minimum_m':low,'maximum_m':high}


def _strict_reproject(a, transform, src_crs, dst_transform):
    """Reject output without complete valid support; never renormalize over holes."""
    mask=~np.ma.getmaskarray(a)
    if not np.isfinite(a.data[mask]).all():
        raise ValueError('Nonfinite valid source elevations')
    out=np.full((65,65),NODATA,dtype='float32')
    support=np.full((65,65),-1,dtype='float32')
    kwargs={'src_transform':transform,'src_crs':src_crs,'dst_transform':dst_transform,
            'dst_crs':CRS.from_epsg(3857),'resampling':Resampling.bilinear,
            'num_threads':1,'warp_mem_limit':32}
    reproject(np.asarray(a.filled(NODATA),dtype='float32'),out,
              src_nodata=NODATA,dst_nodata=NODATA,**kwargs)
    # Zeros are real mask values, not NoData: missing contributors cannot be ignored.
    reproject(mask.astype('float32'),support,src_nodata=None,dst_nodata=-1,**kwargs)
    if np.any(support<1-1e-6) or np.any(out==NODATA) or not np.isfinite(out).all():
        raise ValueError('Missing source support; refusing to interpolate terrain holes')
    if out.min() < -500 or out.max() > 9000:
        raise ValueError('Reprojected elevation outside physical screen')
    return out,support


def validate_patch(path, bounds_4326):
    bounds,transform=patch_grid(bounds_4326)
    with rasterio.open(path) as src:
        if src.driver!='GTiff' or src.crs.to_epsg()!=3857 or src.count!=1 or src.dtypes!=('float32',) or (src.height,src.width)!=(65,65):
            raise ValueError('Patch CRS, dimensions or representation changed')
        if not np.allclose(tuple(src.transform),tuple(transform),rtol=0,atol=1e-6) or not np.allclose(src.bounds,bounds,rtol=0,atol=1e-6):
            raise ValueError('Patch geographic coverage differs from target grid')
        if src.nodata!=NODATA or src.units!=('m',):
            raise ValueError('Missing elevation-unit or NoData declaration')
        a=src.read(1,masked=True)
        if np.ma.getmaskarray(a).any() or not np.isfinite(a.data).all() or a.min() < -500 or a.max() > 9000:
            raise ValueError('Patch contains missing or unrealistic elevations')
        return {'path':str(path),'sha256':file_hash(path),'bytes':Path(path).stat().st_size,
                'crs':'EPSG:3857','shape':[65,65],'pixel_type':'float32','bounds':list(src.bounds),
                'geographic_bounds_4326':list(transform_bounds(src.crs,'EPSG:4326',*src.bounds)),
                'target_requested_bounds_4326':list(bounds_4326),
                'transform':list(src.transform),'pixel_spacing_projected_m':list(src.res),
                'nodata':src.nodata,'nodata_pixels':0,'valid_fraction':1.0,'elevation_unit':'m',
                'minimum_m':float(a.min()),'maximum_m':float(a.max()),'center_elevation_m':float(a[32,32]),
                'vertical_datum':'NAVD88; orthometric source heights retained, no vertical conversion'}


def extract_patch(source, destination, bounds_4326, expected_sha256):
    """Crop locally, reproject horizontally, and keep all source samples unchanged."""
    if file_hash(source)!=expected_sha256:raise ValueError('Source tile checksum changed')
    target=Path(destination)
    if target.exists() or target.with_suffix('.part').exists():
        raise ValueError('Existing patch; refuse overwrite')
    bounds,dst_transform=patch_grid(bounds_4326)
    with rasterio.Env(PROJ_NETWORK='OFF',GDAL_NUM_THREADS='1'):
        with rasterio.open(source) as src:
            if src.crs.to_epsg()!=4269 or src.count!=1 or src.dtypes!=('float32',):
                raise ValueError('Unexpected pre-staged source representation')
            needed=transform_bounds(3857,src.crs,*bounds,densify_pts=21)
            w=window_from_bounds(*needed,transform=src.transform)
            left=math.floor(w.col_off)-4;top=math.floor(w.row_off)-4
            right=math.ceil(w.col_off+w.width)+4;bottom=math.ceil(w.row_off+w.height)+4
            if left<0 or top<0 or right>src.width or bottom>src.height:
                raise ValueError('Source does not cover padded target footprint')
            win=Window(left,top,right-left,bottom-top)
            data=src.read(1,window=win,masked=True)
            out,support=_strict_reproject(data,src.window_transform(win),src.crs,dst_transform)
            details={'source_window':[left,top,right-left,bottom-top],
                     'resampling':'bilinear on valid source data only; complete mask support required',
                     'minimum_valid_support':float(support.min()),'holes_filled':False,
                     'horizontal_operation':'NAD83 EPSG:4269 -> EPSG:3857 via GDAL/PROJ; network grid downloads disabled',
                     'vertical_operation':'none; NAVD88 source elevations retained',
                     'source_native_spacing_degrees':list(src.res),'source_sha256':expected_sha256,
                     'software':{'rasterio':rasterio.__version__,'gdal':rasterio.__gdal_version__,'proj':rasterio.__proj_version__}}
        target.parent.mkdir(parents=True,exist_ok=True)
        part=target.with_suffix('.part')
        with rasterio.open(part,'w',driver='GTiff',width=65,height=65,count=1,dtype='float32',
                           crs=3857,transform=dst_transform,nodata=NODATA,compress='deflate') as dst:
            dst.write(out,1);dst.set_band_unit(1,'m')
            dst.update_tags(source_provider='USGS 3DEP',source_sha256=expected_sha256,
                            source_horizontal_datum='NAD83',vertical_datum='NAVD88',
                            resampling='bilinear; complete valid support required',holes_filled='false')
        validated=validate_patch(part,bounds_4326)
        part.replace(target)
        validated['path']=str(target)
        return {'validation':validated,'derivation':details}
