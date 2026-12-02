#include <stdio.h>    // snprintf, perror, fprintf y stderr
#include <stdlib.h>   // exit
#include <errno.h>    // errno, para distinguir el final de readdir de un error
#include <dirent.h>   // funciones para manejar directorios
#include <fcntl.h>    // open y sus flags O_*
#include <unistd.h>   // write y close
#include <sys/stat.h> // funciones para obtener información de archivos

#define SALIDA "/tmp/lista_sz"

int main(void)
{
  DIR *dir;
  int fd;
  struct dirent *entry;
  struct stat file_stat;
  char linea[1024];
  int n;
  int ret = 0; // código de salida: 0 = éxito, 1 = error

  fd = open(SALIDA, O_WRONLY | O_CREAT | O_TRUNC, 0644);
  if (fd == -1)
  {
    perror("open " SALIDA); // con perror me aseguro de sacar el mensaje de error real
    exit(1);
  }

  dir = opendir(".");
  if (dir == NULL)
  {
    perror("opendir");
    close(fd); // por elegancia cerramos por si acaso aunque el SO lo cierra igualmente (podemos verlo con strace)
    exit(1);
  }

  errno = 0;
  while ((entry = readdir(dir)) != NULL)
  {
    // uso lstat por seguridad, porque en FS de red tipo NFS o distribuidos puede no darnos el atributo correcto
    if (lstat(entry->d_name, &file_stat) == -1)
    {
      perror(entry->d_name); // aviso y sigo con el resto
      errno = 0;
      continue;
    }

    if (S_ISREG(file_stat.st_mode)) // Omitimos directorios y enlaces como en la actividad 1
    {
      // en Linux ':' puede ir en un nombre, el script coge el tamaño tras el ÚLTIMO ':'
      n = snprintf(linea, sizeof(linea), "%s:%lld\n", entry->d_name, (long long)file_stat.st_size);
      if (write(fd, linea, n) != n)
      {
        perror("write " SALIDA);
        ret = 1;
        break; // salgo del bucle y el cierre se hace una sola vez, abajo
      }
    }
    errno = 0;
  }

  if (ret == 0 && errno != 0) // readdir ha devuelto NULL por un error, no por llegar al final
  {
    perror("readdir");
    ret = 1;
  }

  // punto único de salida: se cierra todo aquí, haya ido bien o mal
  if (closedir(dir) == -1)
    perror("closedir");

  if (close(fd) == -1)
  {
    perror("close " SALIDA);
    ret = 1;
  }

  exit(ret);
}
