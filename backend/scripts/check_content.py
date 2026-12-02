"""Offline smoke test: python -m scripts.check_content. Does not write to MySQL."""
import json
import math
from pathlib import Path
from tempfile import TemporaryDirectory
from app.core.config import BACKEND_DIR
from app.services.html_inspection import inspect_html
from app.services.text_inspection import inspect_text

def main():
    base=BACKEND_DIR/'.pytest_work';base.mkdir(exist_ok=True)
    with TemporaryDirectory(prefix='content-check-',dir=base) as folder:
        folder=Path(folder)
        markup=folder/'page.html';visible=folder/'visible_text.txt'
        markup.write_text('<html lang="tr"><head><title>Modül testi</title></head><body><form action="/login" method="post"><input type="password"></form></body></html>',encoding='utf-8')
        visible.write_text('Hesabınıza giriş yapmak için şifrenizi yazın. Bu bir modül testidir.',encoding='utf-8')
        html=inspect_html(markup,'https://example.com/')
        text=inspect_text(visible,html.data['declaredLanguage'])
        assert html.status=='completed',html.error_message
        assert text.status=='completed',text.error_message
        assert text.data['embeddingStatus']=='completed',text.data['embeddingError']
        vector=text.data['embedding']['vector']
        assert len(vector)==384 and abs(math.sqrt(sum(v*v for v in vector))-1)<1e-6
        repeat=inspect_text(visible,'tr').data['embedding']['vector']
        assert abs(sum(x*y for x,y in zip(vector,repeat))-1)<1e-6
        assert html.data['metrics']['passwordFieldCount']==1
        print(json.dumps({'status':'passed','textModel':text.data['embedding']['modelId'],
                          'dimensions':384,'l2Norm':math.sqrt(sum(v*v for v in vector)),
                          'repeatCosine':sum(x*y for x,y in zip(vector,repeat)),
                          'wordCount':text.data['wordCount'],'htmlNodes':html.data['metrics']['nodeCount'],
                          'passwordFields':1,'riskCalculated':False},indent=2))

if __name__=='__main__': main()
