class MasterSlaveRouter:
    """
    A database router to send all write operations to the primary 'default'
    database, and all read operations to the 'replica' database.
    """
    def db_for_read(self, model, **hints):
        """
        Reads go to replica database, unless specifically routed.
        """
        return 'replica'

    def db_for_write(self, model, **hints):
        """
        Writes always go to the default primary database.
        """
        return 'default'

    def allow_relation(self, obj1, obj2, **hints):
        """
        Allow relations between objects in both databases.
        """
        return True

    def allow_migrate(self, db, app_label, model_name=None, **hints):
        """
        Only run migrations on the primary 'default' database.
        """
        if db == 'replica':
            return False
        return True
