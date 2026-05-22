#
## **Proyecto azulejo**

[Repositorio principal para el Proyecto Peaje Azulejo](http://gitlab.alcaravan.com.ve/jonathanperezy195/pp_azulejo), con el uso de docker, odoo y otras herramientas que puedan ser necesarias para la facil implementacion de cada instancia.</p>

#
## **Generar instancia**
>>
> El archivo <strong>bin</strong> permite generar y montar nuevas instancias a partir de un sencillo comando, cada
> instancia creada tomara el subfijo de "_odoo" y "_database" para el contenedor de odoo y postgres respectivamente.
>
	$ ./bin <name>
> Esto genera como resultado que sea creada una instancia nueva con dos contenedores los cuales son:
> 1. mi_nueva_instancia_odoo
> 2. mi_nueva_instancia_postgres
> 
>
> <p>Para instancias adicionales ejemplo: </br>
> Donde -p es el puerto para odoo y db el puerto para postgres, ambos puertos no debe estar en uso. </p>
> 	
	$ ./bin <new instance> -p <odoo port> -db <postgres por>

> Otras flags de utilidad:
> 1. Actualizar uno o varios modulos : -u module1,module2 -d database_name
>
    $ ./bin <name> -u <module or modules> -d <database name>
> 2. Reescribir el archivo odoo.conf y docker-compose de una instancia existente: -r
>   
	$ ./bin <name> -r
> 3. Crear archivos de instancia (odoo.conf y docker-compose)
>
    $ ./bin <name> -stop -p <odoo port> -db <postgres port>

> <p> Nota: Las instancias generadas quedaran almacenadas en la ruta /home/user/pp_azulejo/nombre_instancia/</p>
> <p> Opcionalmente, se puede ejecutar el comando con la banderilla -global para generar un comando de uso desde
> cualquier punto del equipo, quedando disponible el comando <strong>azulejo</strong>  con el mismo comportamiento del archivo bin. </p>

>
	$ ./bin -global

> <strong>Importante: <span style="color:red">Todas las configuraciones para el archivo odoo.conf debe hacerse en el archivo de la instancia, el archivo de configuracion ubicado en /config/ no debe ser modificado.</span></strong>
