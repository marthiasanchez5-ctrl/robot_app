import asyncio
from collections import deque

from bleak import BleakClient, BleakScanner

import protocol as P


class RobotBLE:

    def __init__(self, on_state=None):
        self.client = None
        self.on_state = on_state or (lambda s: None)
        self.cmds = deque()
        self.joy = (0, 0)
        self._task = None

    @property
    def connected(self):
        return (
            self.client is not None
            and self.client.is_connected
        )

    # Buscar dispositivos BLE
    async def scan(self, timeout=8.0):
        self.on_state("buscando")

        try:
            devs = await BleakScanner.discover(
                timeout=timeout
            )

            resultados = [
                (d.name or "Sin nombre", d.address)
                for d in devs
            ]

            return resultados

        except Exception as e:
            print("Error BLE:", repr(e))
            self.on_state("error")
            raise

        finally:
            self.on_state(
                "conectado" if self.connected
                else "desconectado"
            )

    # Conectar dispositivo
    async def connect(self, address):
        await self.disconnect()
        self.on_state("conectando")

        try:
            self.client = BleakClient(
                address,
                disconnected_callback=self._perdida
            )

            await self.client.connect()

            self.on_state("conectado")
            return True

        except Exception as e:
            print("Error de conexion:", repr(e))
            self.client = None
            self.on_state("error")
            return False

    # Desconectar dispositivo
    async def disconnect(self):

        if self._task:
            self._task.cancel()
            self._task = None

        if self.client:
            try:
                await self.client.disconnect()

            except Exception as e:
                print("Error al desconectar:", repr(e))

        self.client = None
        self.cmds.clear()
        self.joy = (0, 0)
        self.on_state("desconectado")

    # Perdida de conexion
    def _perdida(self, _client):
        self.joy = (0, 0)
        self.cmds.clear()
        self.on_state("desconectado")

    # Joystick en modo diagnostico
    def set_joystick(self, x, y):
        self.joy = (x, y)

    # Registrar comandos sin transmitirlos
    def send(self, cmd):
        if self.connected:
            print("Diagnostico:", repr(cmd))
