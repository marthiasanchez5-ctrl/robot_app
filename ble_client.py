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

    async def scan(self, timeout=8.0):
        self.on_state("buscando")

        try:
            devs = await BleakScanner.discover(
                timeout=timeout
            )

            return [
                (d.name or "Sin nombre", d.address)
                for d in devs
            ]

        finally:
            self.on_state(
                "conectado" if self.connected
                else "desconectado"
            )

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

            self._task = asyncio.create_task(
                self._tx_loop()
            )

            return True

        except Exception as e:
            print("Error BLE:", repr(e))
            self.client = None
            self.on_state("error")
            return False

    async def disconnect(self):

        if self._task:
            self._task.cancel()
            self._task = None

        if self.client:
            try:
                await self.client.disconnect()
            except Exception as e:
                print(repr(e))

        self.client = None
        self.joy = (0, 0)
        self.cmds.clear()

        self.on_state("desconectado")

    def _perdida(self, client):
        self.joy = (0, 0)
        self.cmds.clear()
        self.on_state("desconectado")

    def set_joystick(self, x, y):
        self.joy = (x, y)

    def send(self, cmd):
        if self.connected:
            self.cmds.append(
                "SIM:" + cmd.strip() + "\n"
            )

    async def _write(self, mensaje):
        await self.client.write_gatt_char(
            P.RX_UUID,
            mensaje.encode(),
            response=True
        )

    async def _tx_loop(self):
        anterior = None

        try:
            while self.connected:

                while self.cmds:
                    await self._write(
                        self.cmds.popleft()
                    )

                x, y = self.joy

                mensaje = (
                    "SIM:" +
                    P.direccion(x, y) +
                    "\n"
                )

                if mensaje != anterior:
                    await self._write(mensaje)
                    anterior = mensaje

                await asyncio.sleep(0.1)

        except asyncio.CancelledError:
            raise

        except Exception as e:
            print("Error de envio:", repr(e))
            self.on_state("error")
