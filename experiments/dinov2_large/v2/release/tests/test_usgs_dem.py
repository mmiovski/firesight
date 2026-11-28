from pathlib import Path
import numpy as np
import pytest
rasterio=pytest.importorskip('rasterio')
from rasterio.transform import from_origin
from firesight.data.usgs_dem import patch_grid,tile_integrity,extract_patch,validate_patch,NODATA
from firesight.data.figlib_acquisition import file_hash

BOUNDS=(-116.6273,33.37362,-116.6173,33.38362)


def source(path, *, arc=1/3, crs=4269, missing=False, unit='m', extent='full', infinite=False):
    res=arc/3600
    size=256
    left=-116.6223-size*res/2;top=33.37862+size*res/2
    if extent=='wrong':left=-115
    a=np.full((size,size),1000,dtype='float32')
    if missing:a[110:146,110:146]=NODATA
    if infinite:a[0,0]=float('inf')
    with rasterio.open(path,'w',driver='GTiff',width=size,height=size,count=1,dtype='float32',
                       crs=crs,transform=from_origin(left,top,res,res),nodata=NODATA) as dst:
        dst.write(a,1);dst.set_band_unit(1,unit)
    return path


def test_patch_covers_original_request_and_reproduces_square_pixels():
    bounds,t=patch_grid(BOUNDS)
    from pyproj import Transformer
    tx=Transformer.from_crs(4326,3857,always_xy=True)
    p0=tx.transform(*BOUNDS[:2]);p1=tx.transform(*BOUNDS[2:])
    assert bounds[0]<=p0[0]+1e-6 and bounds[1]<=p0[1]+1e-6 and bounds[2]>=p1[0]-1e-6 and bounds[3]>=p1[1]-1e-6
    assert abs(t.a+t.e)<1e-10 and t.a>0
    with pytest.raises(ValueError):patch_grid(BOUNDS,64)


@pytest.mark.parametrize('arc',[1/3,1])
def test_constant_surface_survives_authorized_reprojection(tmp_path,arc):
    p=source(tmp_path/'source.tif',arc=arc)
    proof=tile_integrity(p,file_hash(p),arc)
    assert proof['all_blocks_decoded'] and proof['native_arc_seconds']==arc
    dst=tmp_path/'patch.tif'
    result=extract_patch(p,dst,BOUNDS,file_hash(p))
    assert not result['derivation']['holes_filled']
    assert result['validation']['shape']==[65,65] and result['validation']['valid_fraction']==1
    assert result['validation']['minimum_m']==1000 and result['validation']['maximum_m']==1000
    assert validate_patch(dst,BOUNDS)['elevation_unit']=='m'


def test_missing_native_support_is_not_interpolated(tmp_path):
    p=source(tmp_path/'source.tif',missing=True)
    proof=tile_integrity(p,file_hash(p),1/3)
    assert proof['nodata_pixels']>0
    dst=tmp_path/'patch.tif'
    with pytest.raises(ValueError,match='Missing source support'):extract_patch(p,dst,BOUNDS,file_hash(p))
    assert not dst.exists()


@pytest.mark.parametrize('failure',['hash','crs','resolution','units','nonfinite'])
def test_invalid_source_integrity_fails(tmp_path,failure):
    p=source(tmp_path/'source.tif',crs=4326 if failure=='crs' else 4269,
             unit='ft' if failure=='units' else 'm',infinite=failure=='nonfinite')
    expected='0'*64 if failure=='hash' else file_hash(p)
    with pytest.raises(ValueError):tile_integrity(p,expected,1 if failure=='resolution' else 1/3)


def test_wrong_geographic_tile_is_rejected(tmp_path):
    p=source(tmp_path/'source.tif',extent='wrong')
    with pytest.raises(ValueError,match='cover'):extract_patch(p,tmp_path/'patch.tif',BOUNDS,file_hash(p))


def test_truncated_geotiff_fails_decoding_even_if_hash_is_recorded(tmp_path):
    p=source(tmp_path/'source.tif')
    p.write_bytes(p.read_bytes()[:p.stat().st_size//2])
    with pytest.raises((rasterio.errors.RasterioIOError,ValueError)):tile_integrity(p,file_hash(p),1/3)


def test_existing_output_cannot_be_overwritten(tmp_path):
    p=source(tmp_path/'source.tif');dst=tmp_path/'patch.tif';dst.write_bytes(b'existing')
    with pytest.raises(ValueError,match='overwrite'):extract_patch(p,dst,BOUNDS,file_hash(p))
    assert dst.read_bytes()==b'existing'


def test_shifted_output_georeferencing_fails(tmp_path):
    p=source(tmp_path/'source.tif');dst=tmp_path/'patch.tif'
    extract_patch(p,dst,BOUNDS,file_hash(p))
    shifted=tuple(x+.01 for x in BOUNDS)
    with pytest.raises(ValueError,match='coverage'):validate_patch(dst,shifted)


def test_matches_a_frozen_successful_arcgis_export_geometry():
    bounds,_=patch_grid((-116.81307,33.15492,-116.80307,33.16492))
    # Independent reference: recorded BM export response from the earlier acquisition.
    reference=(-13003679.747046273,3915885.1019883184,-13002349.998843836,3917214.850190756)
    assert np.allclose(bounds,reference,rtol=0,atol=1e-6)


def test_even_one_missing_native_pixel_is_not_silently_filled(tmp_path):
    p=source(tmp_path/'source.tif')
    with rasterio.open(p,'r+') as im:
        a=im.read(1);a[128,128]=NODATA;im.write(a,1)
    with pytest.raises(ValueError,match='Missing source support'):
        extract_patch(p,tmp_path/'patch.tif',BOUNDS,file_hash(p))
