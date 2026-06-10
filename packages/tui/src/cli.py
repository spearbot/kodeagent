class AgentCLI:
    def __init__(self, verbose: bool = False):
        self.verbose = verbose

    def show_welcome(self, request: str) -> None:
        print(f"Request: {request}")

    def show_interrupt(self) -> None:
        print("\nInterrupted by user")

    def show_error(self, message: str) -> None:
        print(f"Error: {message}")

    def show_goodbye(self) -> None:
        print("Done.")

    def print(self, output: str) -> None:
        print(output)
