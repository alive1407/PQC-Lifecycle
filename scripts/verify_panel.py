from pathlib import Path
import tempfile
from panel_report import evaluate,require,ROOT
def verify():
    with tempfile.TemporaryDirectory() as t:
        out=Path(t)
        facts=evaluate(ROOT/'evidence/sessions',ROOT/'evidence/rotations.csv',out)
        require((facts['blocks'],facts['sessions'],facts['checked_calls'],facts['rotations'])==(30,2880,76320,500),'Unexpected release counts')
        for p in out.iterdir():
            require(p.read_bytes()==(ROOT/'panel'/p.name).read_bytes(),'Replay differs for '+p.name)
    print('Validated session, capacity and rotation results. Dashboard matched byte for byte.')
if __name__=='__main__':verify()
