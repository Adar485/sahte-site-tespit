"""Prepare reviewed module JSONL; does not open artifacts or train a model."""
import argparse
import json
from pathlib import Path
from app.ml.dataset import prepare

def reject_constant(value): raise ValueError('non_finite_json_constant:'+value)

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input',type=Path,required=True,help='Explicit reviewed JSONL, not an archive or artifact directory')
    parser.add_argument('--output',type=Path,required=True,help='New output directory, preferably backend/var/training/<run>')
    parser.add_argument('--split-mode',choices=('publisher','grouped'),default='publisher')
    parser.add_argument('--seed',type=int,default=42)
    parser.add_argument('--allow-partial',action='store_true',help='Explicit experimental missing-module policy; URL still required')
    args=parser.parse_args()
    try:
        if args.input.suffix.lower()!='.jsonl': raise ValueError('input_must_be_explicit_jsonl')
        if args.output.exists(): raise ValueError('output_already_exists')
        if args.input.stat().st_size>512*1024*1024: raise ValueError('input_size_limit')
        samples=[]
        with args.input.open(encoding='utf-8-sig') as stream:
            for n,line in enumerate(stream,1):
                if len(line)>2*1024*1024 or n>200000: raise ValueError('input_record_limit')
                if not line.strip(): continue
                row=json.loads(line,parse_constant=reject_constant)
                if not isinstance(row,dict): raise ValueError('JSONL_object_required_at_line_'+str(n))
                samples.append(row)
        payload=prepare(samples,allow_partial=args.allow_partial,split_mode=args.split_mode,seed=args.seed)
        args.output.mkdir(parents=True,exist_ok=False)
        (args.output/'dataset.json').write_text(json.dumps(payload,ensure_ascii=False,allow_nan=False),encoding='utf-8')
        (args.output/'schema.json').write_text(json.dumps(payload['schema'],indent=2),encoding='utf-8')
        (args.output/'split_manifest.json').write_text(json.dumps(payload['split'],indent=2),encoding='utf-8')
        print(json.dumps({'state':'prepared_not_trained','records':len(payload['rows']),'features':len(payload['schema']['feature_names']),
                          'split':payload['split']['summary'],'schema_sha256':payload['schema_sha256']},indent=2))
    except (OSError,ValueError,TypeError,KeyError) as error: parser.exit(2,'Preparation failed: '+str(error)+'\n')

if __name__=='__main__':main()
