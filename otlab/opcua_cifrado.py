"""Cliente OPC UA con Basic256Sha256 + SignAndEncrypt contra opc-plc (para comparar con la captura sin cifrar).

Genera un certificado autofirmado del cliente en /tmp (no se guarda) y lee varios nodos de opc-plc.
docker run --rm --network ot-lab_ot-lab -v "<ruta>/otlab:/w" python:3.12-slim \
  sh -c "pip -q install asyncua && python /w/opcua_cifrado.py"
"""
import asyncio
import datetime
import socket

from asyncua import Client
from asyncua.crypto.security_policies import SecurityPolicyBasic256Sha256
from asyncua import ua
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.x509.oid import NameOID, ExtendedKeyUsageOID

URL = "opc.tcp://172.28.0.20:50000"
URI = "urn:pf-luis:cliente-cifrado"


def certificado():
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    nombre = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "PF cliente cifrado")])
    ahora = datetime.datetime.now(datetime.timezone.utc)
    cert = (x509.CertificateBuilder().subject_name(nombre).issuer_name(nombre).public_key(key.public_key())
            .serial_number(x509.random_serial_number()).not_valid_before(ahora - datetime.timedelta(days=1))
            .not_valid_after(ahora + datetime.timedelta(days=30))
            .add_extension(x509.SubjectAlternativeName([x509.UniformResourceIdentifier(URI),
                                                         x509.DNSName(socket.gethostname())]), critical=False)
            .add_extension(x509.BasicConstraints(ca=False, path_length=None), critical=True)
            .add_extension(x509.KeyUsage(True, True, True, True, False, False, False, False, False), critical=True)
            .add_extension(x509.ExtendedKeyUsage([ExtendedKeyUsageOID.CLIENT_AUTH, ExtendedKeyUsageOID.SERVER_AUTH]), critical=False)
            .sign(key, hashes.SHA256()))
    open("/tmp/c.der", "wb").write(cert.public_bytes(serialization.Encoding.DER))
    open("/tmp/k.pem", "wb").write(key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.TraditionalOpenSSL,
                                                     serialization.NoEncryption()))


async def main():
    certificado()
    c = Client(URL)
    c.application_uri = URI
    await c.set_security(SecurityPolicyBasic256Sha256, "/tmp/c.der", "/tmp/k.pem", mode=ua.MessageSecurityMode.SignAndEncrypt)
    async with c:
        print("conectado:", c.security_policy.URI, c.security_policy.Mode)
        objs = await c.nodes.objects.get_children()
        print("objetos:", [ (await o.read_browse_name()).Name for o in objs ][:8])
        for _ in range(5):
            n = c.get_node("ns=3;s=FastUInt1")
            print("FastUInt1 =", await n.read_value())
            await asyncio.sleep(1)


asyncio.run(main())
