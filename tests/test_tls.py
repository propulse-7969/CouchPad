from cryptography import x509
from server.net import certificate

def test_certificate_contains_lan_ip_and_is_reused(tmp_path,monkeypatch):
    monkeypatch.chdir(tmp_path)
    cert,key=certificate('192.168.1.25')
    parsed=x509.load_pem_x509_certificate((tmp_path/cert).read_bytes())
    names=parsed.extensions.get_extension_for_class(x509.SubjectAlternativeName).value
    assert str(names.get_values_for_type(x509.IPAddress)[0])=='192.168.1.25'
    original=(tmp_path/key).read_bytes()
    assert certificate('192.168.1.25')==(cert,key)
    assert (tmp_path/key).read_bytes()==original
