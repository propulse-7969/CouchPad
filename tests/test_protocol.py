import pytest
from server.protocol import decode

@pytest.mark.parametrize('raw', ['{}', '{', '[]', '{"t":"stick","id":"L","x":2,"y":0}',
    '{"t":"stick","id":"L","x":NaN,"y":0}', '{"t":"btn","id":"DELETE","d":1}',
    '{"t":"trig","id":"RT","v":-1}', '{"t":"ping","ts":1,"command":"shell"}',
    '{"t":"hello","v":2}', ' '*4097])
def test_invalid_messages(raw):
    with pytest.raises(ValueError): decode(raw)

def test_valid_snapshot():
    message = decode('{"t":"state","buttons":["A","DU"],"L":[0.5,1],"RT":0.7}')
    assert message.R == (0, 0)
    assert message.RT == .7
