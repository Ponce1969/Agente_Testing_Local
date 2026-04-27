El decorador @dataclass del módulo dataclasses genera automáticamente métodos especiales como __init__ , __repr__ y __eq__ .

Para crear objetos inmutables que puedan usarse como keys de diccionario o elementos de set: Hashable: pueden ir en set y dict keys Thread-safe sin locks Previene bugs por mutación accidental

Python 3.10+ permite slots=True , eliminando el __dict__ por instancia:

El tipo Self permite que el type checker infiera correctamente la clase en factories:

asdict() convierte a diccionario. Para tipos no serializables nativamente: