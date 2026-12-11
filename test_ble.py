
import asyncio
from bleak import BleakScanner


async def buscar_dispositivos():

    print("\nBUSCANDO DISPOSITIVOS BLUETOOTH BLE...")
    print("--------------------------------------")

    dispositivos = await BleakScanner.discover(
        timeout=8
    )

    if not dispositivos:
        print("No se encontraron dispositivos BLE.")

    else:
        for dispositivo in dispositivos:

            print("\nNombre:", dispositivo.name)
            print("Dirección:", dispositivo.address)
            print("RSSI:", getattr(dispositivo, "rssi", "No disponible"))

    print("\nBúsqueda finalizada.")


if __name__ == "__main__":
    asyncio.run(buscar_dispositivos())
