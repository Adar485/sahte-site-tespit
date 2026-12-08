"""Explicit offline training entry point; never invoked by backend startup."""
import argparse
import json
from pathlib import Path
from app.ml.training import run_training

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input',type=Path,required=True,help='Previously prepared dataset.json')
    parser.add_argument('--output',type=Path,required=True,help='New experiment directory')
    parser.add_argument('--run-training',action='store_true',required=True,help='Explicitly opt in to fitting XGBoost')
    parser.add_argument('--rounds',type=int,default=200)
    parser.add_argument('--patience',type=int,default=20)
    parser.add_argument('--seed',type=int,default=42)
    args=parser.parse_args()
    try:
        if args.input.suffix.lower()!='.json': raise ValueError('prepared_json_required')
        if args.input.stat().st_size>512*1024*1024: raise ValueError('input_size_limit')
        def reject_constant(value):raise ValueError('non_finite_json_constant:'+value)
        payload=json.loads(args.input.read_text(encoding='utf-8'),parse_constant=reject_constant)
        result=run_training(payload,args.output,rounds=args.rounds,patience=args.patience,seed=args.seed)
        print(json.dumps({'state':result['status'],'validation':result['validation'],'test':result['test']},indent=2))
    except ImportError: parser.exit(2,'Training dependencies missing; install requirements-training.txt first.\n')
    except (OSError,ValueError,TypeError,KeyError) as error: parser.exit(2,'Training failed: '+str(error)+'\n')

if __name__=='__main__':main()
