"""Explicit offline XGBoost runner. No training, IO or heavy imports on import."""
import json
import platform
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from .dataset import validate_prepared
from .features import feature_names
from .metrics import report, select_threshold

def run_training(payload, output, *, rounds=200, patience=20, seed=42):
    validate_prepared(payload)
    if type(rounds) is not int or not 1<=rounds<=10000: raise ValueError('invalid_rounds')
    if type(patience) is not int or not 1<=patience<=rounds: raise ValueError('invalid_patience')
    output=Path(output)
    if output.exists(): raise ValueError('output_already_exists; choose a new run directory')
    # Only an explicit call imports optional packages or starts a fit.
    import numpy as np
    import xgboost as xgb
    rows=payload['rows'];assignment=payload['split']['assignments'];names=list(feature_names())
    partitions={p:[r for r in rows if assignment[r['sample_id']]==p] for p in ('train','validation','test')}
    def matrix(records):
        values=np.asarray([[np.nan if v is None else v for v in r['values']] for r in records],dtype=np.float32)
        return xgb.DMatrix(values,label=[r['label'] for r in records],feature_names=names,missing=np.nan)
    train=matrix(partitions['train']);validation=matrix(partitions['validation'])
    class_counts=Counter(r['label'] for r in partitions['train'])
    params={'objective':'binary:logistic','eval_metric':'logloss','tree_method':'hist',
            'max_depth':4,'eta':.05,'subsample':.8,'colsample_bytree':.8,
            'scale_pos_weight':class_counts[0]/class_counts[1],'seed':seed,'nthread':2}
    history={}
    booster=xgb.train(params,train,num_boost_round=rounds,evals=[(validation,'validation')],
        early_stopping_rounds=patience,evals_result=history,verbose_eval=False)
    end=int(booster.best_iteration)+1
    val_prob=[float(x) for x in booster.predict(validation,iteration_range=(0,end))]
    threshold=select_threshold([r['label'] for r in partitions['validation']],val_prob)
    validation_report=report([r['label'] for r in partitions['validation']],val_prob,threshold)
    # Holdout is not even materialized as a DMatrix until early stopping and threshold choice finish.
    test=matrix(partitions['test'])
    test_prob=[float(x) for x in booster.predict(test,iteration_range=(0,end))]
    test_report=report([r['label'] for r in partitions['test']],test_prob,threshold)
    metadata={'status':'offline_experimental_not_deployed','created_at':datetime.now(timezone.utc).isoformat(),
        'python_version':platform.python_version(),'numpy_version':np.__version__,'xgboost_version':xgb.__version__,
        'schema_sha256':payload['schema_sha256'],'dataset_sha256':payload['payload_sha256'],
        'parameters':params,'best_iteration':end-1,'prediction_iteration_range':[0,end],
        'threshold':threshold,'threshold_selection':'maximum validation F1; higher threshold on ties',
        'validation':validation_report,'test':test_report,'training_class_counts':dict(class_counts),
        'allow_partial':payload['allow_partial'],'observed_availability_masks':sorted({tuple(r['values'][-4:]) for r in partitions['train']}),
        'capture_profile':rows[0]['capture_profile'],'probabilities_calibrated':False,
        'approval_scopes':sorted({r.get('approval_scope') or 'unspecified' for r in rows}),
        'test_policy':'Single offline holdout report; repeated tuning against this report invalidates the holdout.'}
    output.mkdir(parents=True,exist_ok=False)
    booster.save_model(output/'model.json')
    files={'schema.json':payload['schema'],'split_manifest.json':payload['split'],
           'evaluation.json':metadata,'learning_curve.json':history}
    for name,value in files.items():
        (output/name).write_text(json.dumps(value,ensure_ascii=False,indent=2,allow_nan=False),encoding='utf-8')
    return metadata
