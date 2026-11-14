import json
from pathlib import Path
import numpy as np
import pandas as pd
from PIL import Image
from firesight.data.model_dataset import ModelDataset,image_tensor


def fixture(tmp_path):
    root=tmp_path/'artifact';root.mkdir();images=tmp_path/'native';images.mkdir()
    Image.new('RGB',(100,50),(255,0,0)).save(images/'one.jpg')
    frame=pd.DataFrame([{'sample_id':0,'native_path':str(images/'one.jpg'),'local_review_path':'one.jpg','label':1,'sample_weight':1.}])
    frame.to_parquet(root/'samples.parquet',index=False)
    modes=['image','image_lora','temporal','environment','image_environment','full']
    subsets={m:{'common':{s:[0] for s in ['train','validation','test']}} for m in modes}
    (root/'subsets.json').write_text(json.dumps(subsets))
    policy={'image_size':28,'top_banner_mask_fraction':.1,'padding_rgb':[124,116,104],'normalization_mean':[.485,.456,.406],'normalization_std':[.229,.224,.225]}
    (root/'feature_schema.json').write_text(json.dumps({'preprocessing':policy}))
    (root/'normalization.json').write_text(json.dumps({'weather':{'mean':[0]*8,'std':[1]*8},'geographic':{'mean':[0]*27,'std':[1]*27}}))
    weather=np.ones((1,24,8),np.float32);weather[0,0,0]=np.nan
    geo=np.ones((1,27),np.float32);geo[0,2]=np.nan
    for name,value in {'weather':weather,'weather_mask':np.isfinite(weather),'geographic':geo,'geographic_mask':np.isfinite(geo),
                       'temporal_indices':np.array([[-1,-1,-1,0]]),'temporal_mask':np.array([[False,False,False,True]]),
                       'temporal_ages_s':np.array([[np.nan,np.nan,np.nan,0]],np.float32)}.items():np.save(root/(name+'.npy'),value)
    return root,images,policy


def test_missing_values_zero_only_after_scaling_and_mask_preserved(tmp_path):
    root,images,policy=fixture(tmp_path);data=ModelDataset(root,'full','train')[0]
    assert data['images'].shape==(4,3,28,28)
    assert np.isfinite(data['weather']).all() and data['weather'][0,0]==0
    assert not data['weather_mask'][0,0] and data['geographic'][2]==0 and not data['geographic_mask'][2]
    assert not data['images'][:3].any() and data['temporal_mask'].tolist()==[False,False,False,True]
    assert data['label']==1


def test_environment_never_reads_images(tmp_path):
    root,images,policy=fixture(tmp_path);(images/'one.jpg').unlink()
    x=ModelDataset(root,'environment','train')[0]
    assert x['images'].shape==(0,3,28,28)


def test_image_letterbox_shape_and_original_unchanged(tmp_path):
    root,images,policy=fixture(tmp_path);path=images/'one.jpg';original=path.read_bytes();x=image_tensor(path,policy)
    assert x.shape==(3,28,28) and np.isfinite(x).all()
    assert path.read_bytes()==original
    assert np.all(np.abs(x[:,0])<.03)  # top letterbox uses the recorded mean-colour padding
