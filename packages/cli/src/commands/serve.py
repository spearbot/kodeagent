import click


@click.command()
@click.option('--port', default=8080, help="Server port")
@click.option('--host', default='127.0.0.1', help="Server host")
def serve(port: int, host: str) -> None:
    click.echo(f"Serving on {host}:{port}")
