"""Binary phishing metrics; 0=legitimate, 1=phishing, tied scores grouped."""
import math

def validate(labels, probabilities):
    if not labels or len(labels)!=len(probabilities): raise ValueError('empty_or_mismatched_predictions')
    if any(type(y) is not int or y not in (0,1) for y in labels): raise ValueError('binary_labels_required')
    if any(type(p) not in (int,float) or not math.isfinite(p) or not 0<=p<=1 for p in probabilities):
        raise ValueError('invalid_probabilities')

def report(labels, probabilities, threshold=.5):
    validate(labels,probabilities)
    if not math.isfinite(threshold) or not 0<=threshold<=1: raise ValueError('invalid_threshold')
    predicted=[int(p>=threshold) for p in probabilities]
    tn=sum(y==0 and p==0 for y,p in zip(labels,predicted)); fp=sum(y==0 and p==1 for y,p in zip(labels,predicted))
    fn=sum(y==1 and p==0 for y,p in zip(labels,predicted)); tp=sum(y==1 and p==1 for y,p in zip(labels,predicted))
    precision=tp/(tp+fp) if tp+fp else 0.; recall=tp/(tp+fn) if tp+fn else 0.
    positives=sum(labels); negatives=len(labels)-positives
    groups={}
    for y,p in zip(labels,probabilities):
        groups.setdefault(p,[0,0])[y]+=1
    # Mann-Whitney rank statistic, assigning half credit for tied positive/negative scores.
    lower_negatives=0; pairs=0.
    for score,(neg,pos) in sorted(groups.items()):
        pairs+=pos*(lower_negatives+.5*neg); lower_negatives+=neg
    seen_positive=0; seen_total=0; ap=0.
    for score,(neg,pos) in sorted(groups.items(),reverse=True):
        seen_positive+=pos;seen_total+=neg+pos
        if positives: ap+=(pos/positives)*(seen_positive/seen_total)
    eps=1e-15
    return {'threshold':threshold,'count':len(labels),'positive_class':'phishing',
        'confusion_matrix':[[tn,fp],[fn,tp]],'confusion_matrix_order':['legitimate','phishing'],
        'accuracy':(tp+tn)/len(labels),'precision':precision,'recall':recall,
        'f1':2*precision*recall/(precision+recall) if precision+recall else 0.,
        'false_positive_rate':fp/negatives if negatives else None,
        'false_negative_rate':fn/positives if positives else None,
        'roc_auc':pairs/(positives*negatives) if positives and negatives else None,
        'average_precision':ap if positives and negatives else None,
        'log_loss':-sum(y*math.log(max(min(p,1-eps),eps))+(1-y)*math.log(max(min(1-p,1-eps),eps)) for y,p in zip(labels,probabilities))/len(labels)}

def select_threshold(labels, probabilities):
    """Maximize validation F1 only; choose the higher threshold on ties. O(n log n)."""
    validate(labels,probabilities)
    if set(labels)!={0,1}: raise ValueError('validation_needs_both_classes')
    groups={}
    for y,p in zip(labels,probabilities):groups.setdefault(p,[0,0])[y]+=1
    groups.setdefault(.5,[0,0]);positives=sum(labels);tp=0;fp=0;best=(-1.,0.)
    for threshold,(neg,pos) in sorted(groups.items(),reverse=True):
        tp+=pos;fp+=neg
        f1=2*tp/(positives+tp+fp) if positives+tp+fp else 0.
        best=max(best,(f1,threshold))
    return best[1]
