"""Keep publisher Class separate from optional per-sample brand labels."""
def verified_label(record,publisher):
    key=record['source_sample_id'].split('_',1)[0]
    if publisher.get('folder_name')!=key:raise ValueError('publisher_id_mismatch')
    label={'legit':0,'legitimate':0,'phish':1}.get(publisher.get('Class','').strip().casefold())
    if label is None:raise ValueError('unknown_publisher_class')
    if record['url'].strip()!=publisher.get('URL','').strip():raise ValueError('publisher_url_mismatch')
    if record['folder_label_hint']!=('phish' if label else 'legitimate'):raise ValueError('label_folder_conflict')
    # The archived Label tag may be a brand name or empty. It never decides Class.
    tag=record.get('raw_label_tag','').strip().casefold()
    if tag in {'legit','legitimate','phish'} and {'legit':0,'legitimate':0,'phish':1}[tag]!=label:
        raise ValueError('raw_class_tag_conflict')
    return label
