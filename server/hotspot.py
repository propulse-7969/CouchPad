"""Windows Mobile hotspot status for the desktop window. Read-only, and needs no admin rights."""
import ipaddress
import json
import socket
import subprocess
import sys

# Windows' internet sharing always gives the laptop 192.168.137.1 and its hotspot clients 192.168.137.x.
HOTSPOT_NETWORK = ipaddress.ip_network('192.168.137.0/24')
SETTINGS_URI = 'ms-settings:network-mobilehotspot'

# The Windows Runtime tethering API reports state, network name and client count without elevation.
_QUERY = r'''
try {
 $null=[Windows.Networking.Connectivity.NetworkInformation,Windows.Networking.Connectivity,ContentType=WindowsRuntime]
 $null=[Windows.Networking.NetworkOperators.NetworkOperatorTetheringManager,Windows.Networking.NetworkOperators,ContentType=WindowsRuntime]
 $profile=[Windows.Networking.Connectivity.NetworkInformation]::GetInternetConnectionProfile()
 if(-not $profile){ @{state='NoInternet'} | ConvertTo-Json -Compress; exit }
 $m=[Windows.Networking.NetworkOperators.NetworkOperatorTetheringManager]::CreateFromConnectionProfile($profile)
 @{state="$($m.TetheringOperationalState)"; clients=$m.ClientCount; ssid=$m.GetCurrentAccessPointConfiguration().Ssid} | ConvertTo-Json -Compress
} catch { @{state='Unknown'} | ConvertTo-Json -Compress }
'''


def hotspot_address() -> str | None:
    """The laptop's address on its own hotspot, present only while the hotspot is running."""
    try:
        addresses = socket.gethostbyname_ex(socket.gethostname())[2]
    except OSError:
        return None
    return next((a for a in addresses if ipaddress.ip_address(a) in HOTSPOT_NETWORK), None)


def hotspot_status() -> dict:
    """{'state': 'On' | 'Off' | 'InTransition' | 'NoInternet' | 'Unknown', 'ssid', 'clients', 'address'}."""
    status = {'state': 'Unknown', 'ssid': None, 'clients': None}
    if sys.platform == 'win32':
        try:
            result = subprocess.run(['powershell.exe', '-NoProfile', '-NonInteractive', '-Command', _QUERY],
                                    capture_output=True, text=True, timeout=10,
                                    creationflags=0x08000000)  # CREATE_NO_WINDOW: no console flash
            status.update(json.loads(result.stdout.strip() or '{}'))
        except (OSError, ValueError, subprocess.SubprocessError):
            pass
    status['address'] = hotspot_address()
    if status['state'] == 'Unknown':  # no answer from Windows: judge by the hotspot's own address
        status['state'] = 'On' if status['address'] else 'Off'
    if status['state'] == 'On' and not status['address']:
        status['address'] = '192.168.137.1'
    return status
