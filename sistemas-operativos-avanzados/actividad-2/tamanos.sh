#!/usr/bin/env bash

if [ ! -x ./lista_size ]
then
  echo "lista_size no existe o no es ejecutable" >&2
  exit 1
fi

# si lista_size falla paro, para no calcular sobre un /tmp/lista_sz viejo
if ! ./lista_size
then
  echo "Error ejecutando ./lista_size" >&2
  exit 1
fi

if [ ! -f /tmp/lista_sz ]
then
  echo "fichero /tmp/lista_sz no existe" >&2
  exit 1
fi

n=0
maxsize=0
minsize=0
totalsize=0
fnamemaxsize=""
fnameminsize=""

# leo linea a linea; IFS= y -r para respetar espacios y '\' en los nombres
while IFS= read -r line
do
  size=${line##*:}  # el tamano es lo que va detras del ULTIMO ':'
  fname=${line%:*}  # y el nombre todo lo de alante
  # el tamano tiene que ser un numero: si no, no lo meto en $(( )), porque
  # bash evaluaria el texto como expresion y podria ejecutar ordenes
  if [[ ! $size =~ ^[0-9]+$ ]]
  then
    echo "linea ignorada, tamano no numerico: $line" >&2
    continue
  fi
  n=$((n + 1))
  # el primer fichero inicializa el minimo y el maximo (asi cuentan los vacios)
  if [ "$n" -eq 1 ] || [ "$size" -lt "$minsize" ]
  then
    minsize=$size
    fnameminsize=$fname
  fi
  if [ "$n" -eq 1 ] || [ "$size" -gt "$maxsize" ]
  then
    maxsize=$size
    fnamemaxsize=$fname
  fi
  totalsize=$((totalsize + size))
done < /tmp/lista_sz

if [ "$n" -eq 0 ]
then
  echo "No hay ficheros en el directorio"
  exit 0
fi

echo "Tamano total: $totalsize bytes"
echo "Fichero mas grande: $fnamemaxsize -> $maxsize bytes"
echo "Fichero mas pequeno: $fnameminsize -> $minsize bytes"
