class StreamingUI:
    def show_thinking(self, message: str) -> None:
        print(message)

    def show_plan(self, plan: object) -> None:
        print(f"Plan generated")

    def show_step_start(self, step: object) -> None:
        pass

    def on_token(self, token: str) -> None:
        pass

    def show_verification_failed(self, reason: str) -> None:
        print(f"Verification failed: {reason}")

    def show_retry(self, step: object) -> None:
        print("Retrying...")

    def format_result(self, step: object, result: object) -> str:
        return str(result)

    def show_success(self, plan: object) -> None:
        print("Plan completed successfully")

    def format_final_summary(self) -> str:
        return "Session complete."

    def show_interrupt(self) -> None:
        print("Interrupted")
