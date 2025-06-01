import os
import sys
import tkinter as tk
import tkinter.messagebox as messagebox
from typing import Callable, Optional

import ttkbootstrap as ttk

from src.client.args import get_config_overrides, parse_tkinter_arguments
from src.client.core.client import ClientCore
from src.client.state import ApplicationState
from src.common.config import ClientConfig, load_client_config
from src.common.logger import logger, setup_logging


class WhisperApp:
    def __init__(self, config: ClientConfig) -> None:
        try:
            # Try to use ttkbootstrap's Window class
            self.root = ttk.Window(
                title="Whisper",
                themename="superhero",  # Modern dark theme
                size=(1024, 768),
                position=(100, 100),
                minsize=(800, 600),
            )
            self.root.place_window_center()
        except (AttributeError, TypeError):
            # Fallback to standard tkinter
            self.root = tk.Tk()
            self.root.title("Whisper")
            self.root.geometry("1024x768+100+100")
            self.root.minsize(800, 600)
            self.root.state("zoomed")

        self._app_state = ApplicationState()
        self._client_core = ClientCore(client_config=config, app_state=self._app_state)
        self._config = config

        # Initialize main frame to hold all views
        self.main_frame = ttk.Frame(self.root)
        self.main_frame.pack(fill="both", expand=True, padx=40, pady=40)

        # Start with unauthenticated view
        self.unauthenticated_view()

    def unauthenticated_view(self) -> None:
        """Display login page with option to register."""
        # Clear any existing widgets in main_frame
        for widget in self.main_frame.winfo_children():
            widget.destroy()

        # Create a centered login frame with card styling
        login_frame = ttk.Frame(self.main_frame)
        login_frame.pack(expand=True, fill="both", padx=20, pady=20)

        # Add a card container
        card = ttk.Frame(login_frame)
        try:
            # Try to apply ttkbootstrap styling
            card.configure(style="secondary.TFrame")
        except tk.TclError:
            pass

        card.pack(
            expand=True, fill="both", padx=(50, 50), pady=(20, 50), ipadx=20, ipady=20
        )

        # Login header
        header_frame = ttk.Frame(card)
        header_frame.pack(fill="x", pady=(20, 30))

        # App logo/brand
        brand_frame = ttk.Frame(header_frame)
        brand_frame.pack(pady=10)

        # App icon placeholder
        icon_label = ttk.Label(
            brand_frame, text="WHISPER", font=("TkDefaultFont", 24, "bold")
        )
        try:
            # Try to apply ttkbootstrap styling
            icon_label.configure(style="primary.TLabel")
        except tk.TclError:
            # Fallback to standard colors
            icon_label.configure(foreground="#3B71CA")  # Primary blue color
        icon_label.pack()

        # Title
        title_label = ttk.Label(
            header_frame, text="Chat Client Login", font=("TkDefaultFont", 16, "bold")
        )
        title_label.pack(pady=10)

        # Server status frame
        status_frame = ttk.Frame(card)
        status_frame.pack(fill="x", pady=5, padx=30)

        # Connect to server if not connected
        if not self._client_core.is_connected:
            # Check what UI components are available
            use_meter = False
            connecting_indicator = None
            status_label = None

            try:
                # Check if the Meter widget is available
                if hasattr(ttk, "Meter"):
                    # Create a basic Meter first
                    meter_class = getattr(ttk, "Meter")
                    connecting_indicator = meter_class(status_frame)

                    # Try to set Meter properties - avoid using configure for these properties
                    try:
                        # These are actually properties, not configuration options
                        setattr(connecting_indicator, "amountused", 25)
                        setattr(
                            connecting_indicator, "subtext", "Connecting to server..."
                        )
                        setattr(connecting_indicator, "metersize", 150)
                        setattr(connecting_indicator, "textright", " ")
                        setattr(connecting_indicator, "stripethickness", 10)
                    except (AttributeError, TypeError):
                        pass

                    connecting_indicator.pack(pady=10)
                    use_meter = True
                else:
                    raise AttributeError("Meter not available")
            except (AttributeError, TypeError):
                # Fallback to standard progress bar
                connecting_indicator = ttk.Progressbar(
                    status_frame, mode="indeterminate"
                )
                connecting_indicator.pack(fill="x", pady=10)
                connecting_indicator.start(10)

                status_label = ttk.Label(status_frame, text="Connecting to server...")
                status_label.pack(pady=5)

            # Try to connect
            self.root.update()
            success = self._client_core.connect(
                self._config.server_host, self._config.server_port
            )

            if not success:
                if use_meter and connecting_indicator is not None:
                    # Update Meter for connection failure
                    try:
                        # Try to set properties directly
                        setattr(connecting_indicator, "amountused", 100)
                        setattr(
                            connecting_indicator,
                            "subtext",
                            "Failed to connect to server",
                        )
                    except (AttributeError, TypeError):
                        pass

                    # Try to apply a style - this is a legitimate configure option
                    try:
                        connecting_indicator.configure(style="danger.TMeter")
                    except tk.TclError:
                        pass
                else:
                    # Handle standard progress bar
                    if connecting_indicator and hasattr(connecting_indicator, "stop"):
                        connecting_indicator.stop()

                    if status_label:
                        status_label.configure(text="Failed to connect to server")
                        try:
                            status_label.configure(foreground="red")
                        except tk.TclError:
                            pass
                return
            else:
                if use_meter and connecting_indicator is not None:
                    # Update Meter for connection success
                    try:
                        # Try to set properties directly
                        setattr(connecting_indicator, "amountused", 100)
                        setattr(connecting_indicator, "subtext", "Connected to server")
                    except (AttributeError, TypeError):
                        pass

                    # Try to apply a style - this is a legitimate configure option
                    try:
                        connecting_indicator.configure(style="success.TMeter")
                    except tk.TclError:
                        pass

                    # Allow user to see success before removing
                    self.root.after(800, connecting_indicator.destroy)
                else:
                    # Handle standard progress bar
                    if connecting_indicator and hasattr(connecting_indicator, "stop"):
                        connecting_indicator.stop()

                    if connecting_indicator and hasattr(
                        connecting_indicator, "destroy"
                    ):
                        connecting_indicator.destroy()

                    if status_label:
                        status_label.configure(text="Connected to server")
                        try:
                            status_label.configure(foreground="green")
                        except tk.TclError:
                            pass

        # Login form
        form_frame = ttk.Frame(card)
        form_frame.pack(fill="both", expand=True, padx=30)

        # Username field
        username_frame = ttk.Frame(form_frame)
        username_frame.pack(fill="x", pady=10)

        username_label = ttk.Label(
            username_frame, text="Username", font=("TkDefaultFont", 10)
        )
        username_label.pack(anchor="w")

        default_username = self._config.default_username
        registered_username = self._app_state.get_registered_username_for_autofill()
        if registered_username:
            default_username = registered_username

        username_var = tk.StringVar(value=default_username)
        username_entry = ttk.Entry(username_frame, textvariable=username_var, width=40)
        username_entry.pack(fill="x", pady=5)

        # Password field
        password_frame = ttk.Frame(form_frame)
        password_frame.pack(fill="x", pady=10)

        password_label = ttk.Label(
            password_frame, text="Password", font=("TkDefaultFont", 10)
        )
        password_label.pack(anchor="w")

        password_var = tk.StringVar()
        password_entry = ttk.Entry(
            password_frame, textvariable=password_var, show="•", width=40
        )
        password_entry.pack(fill="x", pady=5)

        # Buttons
        button_frame = ttk.Frame(form_frame)
        button_frame.pack(fill="x", pady=30)

        def handle_login() -> None:
            """Handle login button click."""
            username = username_var.get()
            password = password_var.get()

            if not username or not password:
                messagebox.showerror("Error", "Username and password are required.")
                return

            # Show a progress indicator
            progress_frame = ttk.Frame(form_frame)
            progress_frame.pack(fill="x", pady=10)

            progress = ttk.Progressbar(progress_frame, mode="indeterminate")
            try:
                progress.configure(style="primary.Horizontal.TProgressbar")
            except tk.TclError:
                pass

            progress.pack(fill="x", pady=5)
            progress.start(10)

            status_var = tk.StringVar(value="Attempting to log in...")
            status_label = ttk.Label(progress_frame, textvariable=status_var)
            try:
                status_label.configure(style="info.TLabel")
            except tk.TclError:
                pass

            status_label.pack(pady=5)

            self.root.update()  # Update UI before login attempt

            # Initiate login process
            request_initiated = self._client_core.login(username, password)

            if not request_initiated:
                progress.stop()
                progress_frame.destroy()
                messagebox.showerror(
                    "Login Failed",
                    "Failed to initiate login request. Client-side issue or not connected.",
                )
                return

            # Poll for login completion
            self._poll_operation(
                check_success=lambda: self._app_state.is_authenticated(),
                get_error=lambda: self._get_error_string(),
                clear_error=self._app_state.clear_error,
                on_success=self._on_login_success,
                on_failure=lambda: self._on_login_failure(progress_frame, status_var),
                status_label=status_var,
                progress_frame=progress_frame,
            )

        def switch_to_register() -> None:
            """Switch to registration view."""
            self.registration_view()

        # Login button - primary style
        login_btn = ttk.Button(
            button_frame, text="Login", command=handle_login, width=15
        )
        try:
            login_btn.configure(style="primary.TButton")
        except tk.TclError:
            pass

        login_btn.pack(side="left", padx=(0, 10), fill="x", expand=True)

        # Register button - info outline style
        register_btn = ttk.Button(
            button_frame,
            text="Register New Account",
            command=switch_to_register,
            width=15,
        )
        try:
            register_btn.configure(style="info-outline.TButton")
        except tk.TclError:
            pass

        register_btn.pack(side="left", fill="x", expand=True)

        # Footer with app info
        footer_frame = ttk.Frame(card)
        footer_frame.pack(fill="x", pady=10, padx=20)

        footer_text = ttk.Label(
            footer_frame,
            text=f"Server: {self._config.server_host}:{self._config.server_port}",
        )
        try:
            footer_text.configure(style="secondary.TLabel")
        except tk.TclError:
            footer_text.configure(foreground="gray")

        footer_text.pack(side="right")

    def registration_view(self) -> None:
        """Display user registration page."""
        # Implementation similar to login page, with appropriate modifications
        # Clear any existing widgets in main_frame
        for widget in self.main_frame.winfo_children():
            widget.destroy()

        # Create a centered registration frame with card styling
        reg_frame = ttk.Frame(self.main_frame)
        reg_frame.pack(expand=True, fill="both", padx=20, pady=20)

        # Add a card container
        card = ttk.Frame(reg_frame)
        try:
            card.configure(style="secondary.TFrame")
        except tk.TclError:
            pass

        card.pack(
            expand=True, fill="both", padx=(50, 50), pady=(20, 50), ipadx=20, ipady=20
        )

        # Registration header with title
        header_frame = ttk.Frame(card)
        header_frame.pack(fill="x", pady=(20, 30))

        # App logo/brand
        brand_frame = ttk.Frame(header_frame)
        brand_frame.pack(pady=10)

        # App icon placeholder
        icon_label = ttk.Label(
            brand_frame, text="WHISPER", font=("TkDefaultFont", 24, "bold")
        )
        try:
            icon_label.configure(style="primary.TLabel")
        except tk.TclError:
            icon_label.configure(foreground="#3B71CA")

        icon_label.pack()

        # Registration title
        title_label = ttk.Label(
            header_frame,
            text="Register New Account",
            font=("TkDefaultFont", 16, "bold"),
        )
        title_label.pack(pady=10)

        # Form elements for registration
        form_frame = ttk.Frame(card)
        form_frame.pack(fill="both", expand=True, padx=30)

        # Username field
        username_frame = ttk.Frame(form_frame)
        username_frame.pack(fill="x", pady=10)

        username_label = ttk.Label(
            username_frame, text="Username", font=("TkDefaultFont", 10)
        )
        username_label.pack(anchor="w")

        username_var = tk.StringVar()
        username_entry = ttk.Entry(username_frame, textvariable=username_var, width=40)
        username_entry.pack(fill="x", pady=5)

        # Password field
        password_frame = ttk.Frame(form_frame)
        password_frame.pack(fill="x", pady=10)

        password_label = ttk.Label(
            password_frame, text="Password", font=("TkDefaultFont", 10)
        )
        password_label.pack(anchor="w")

        password_var = tk.StringVar()
        password_entry = ttk.Entry(
            password_frame, textvariable=password_var, show="•", width=40
        )
        password_entry.pack(fill="x", pady=5)

        # Confirm Password field
        confirm_frame = ttk.Frame(form_frame)
        confirm_frame.pack(fill="x", pady=10)

        confirm_label = ttk.Label(
            confirm_frame, text="Confirm Password", font=("TkDefaultFont", 10)
        )
        confirm_label.pack(anchor="w")

        confirm_var = tk.StringVar()
        confirm_entry = ttk.Entry(
            confirm_frame, textvariable=confirm_var, show="•", width=40
        )
        confirm_entry.pack(fill="x", pady=5)

        # Password requirements
        requirements_frame = ttk.Frame(form_frame)
        requirements_frame.pack(fill="x", pady=5)

        requirements_label = ttk.Label(
            requirements_frame,
            text="Password must be at least 6 characters",
            font=("TkDefaultFont", 9),
        )
        try:
            requirements_label.configure(style="secondary.TLabel")
        except tk.TclError:
            requirements_label.configure(foreground="gray")

        requirements_label.pack(anchor="w")

        # Buttons for register/back
        button_frame = ttk.Frame(form_frame)
        button_frame.pack(fill="x", pady=30)

        def handle_register() -> None:
            """Handle registration button click."""
            username = username_var.get()
            password = password_var.get()
            confirm_password = confirm_var.get()

            # Validation logic here
            if not username or not password:
                messagebox.showerror("Error", "Username and password are required.")
                return

            if len(username) < 3 or len(username) > 50:
                messagebox.showerror(
                    "Error", "Username must be between 3 and 50 characters."
                )
                return

            if len(password) < 6:
                messagebox.showerror("Error", "Password must be at least 6 characters.")
                return

            if password != confirm_password:
                messagebox.showerror("Error", "Passwords do not match.")
                return

            # Progress indicator for registration
            progress_frame = ttk.Frame(form_frame)
            progress_frame.pack(fill="x", pady=10)

            progress = ttk.Progressbar(progress_frame, mode="indeterminate")
            try:
                progress.configure(style="primary.Horizontal.TProgressbar")
            except tk.TclError:
                pass

            progress.pack(fill="x", pady=5)
            progress.start(10)

            status_var = tk.StringVar(value="Submitting registration...")
            status_label = ttk.Label(progress_frame, textvariable=status_var)
            try:
                status_label.configure(style="info.TLabel")
            except tk.TclError:
                pass

            status_label.pack(pady=5)

            self.root.update()

            # Initiate registration process
            request_initiated = self._client_core.register(username, password)

            if not request_initiated:
                progress.stop()
                progress_frame.destroy()
                messagebox.showerror(
                    "Registration Failed",
                    "Failed to initiate registration request. Please try again or check connection.",
                )
                return

            # Poll for registration completion
            self._poll_operation(
                check_success=lambda: self._is_registration_successful(),
                get_error=lambda: self._get_error_string(),
                clear_error=self._app_state.clear_error,
                on_success=lambda: self._on_registration_success(progress_frame),
                on_failure=lambda: self._on_registration_failure(progress_frame),
                status_label=status_var,
                progress_frame=progress_frame,
            )

        def back_to_login() -> None:
            """Return to login page."""
            self.unauthenticated_view()

        # Register button - primary style
        register_btn = ttk.Button(
            button_frame, text="Register", command=handle_register, width=15
        )
        try:
            register_btn.configure(style="primary.TButton")
        except tk.TclError:
            pass

        register_btn.pack(side="left", padx=(0, 10), fill="x", expand=True)

        # Back button - info outline style
        back_btn = ttk.Button(
            button_frame, text="Back to Login", command=back_to_login, width=15
        )
        try:
            back_btn.configure(style="info-outline.TButton")
        except tk.TclError:
            pass

        back_btn.pack(side="left", fill="x", expand=True)

    def authenticated_view(self) -> None:
        pass

    def _get_error_string(self) -> Optional[str]:
        """Convert the error dict/object from app_state to a string."""
        error = self._app_state.get_last_error()
        if error is None:
            return None
        if isinstance(error, str):
            return error
        if isinstance(error, dict):
            # Try to extract a message from the error dict
            return error.get("message", str(error))
        # Fallback
        return str(error)

    def _poll_operation(
        self,
        check_success: Callable[[], bool],
        get_error: Callable[[], Optional[str]],
        clear_error: Callable[[], None],
        on_success: Callable[[], None],
        on_failure: Callable[[], None],
        status_label: tk.StringVar,
        progress_frame: ttk.Frame,
        interval_ms: int = 500,
        timeout_sec: int = 30,
    ) -> None:
        """Poll for operation completion with timeout."""
        elapsed_ms = 0

        def check_status() -> None:
            nonlocal elapsed_ms

            # Check if operation was successful
            if check_success():
                on_success()
                return

            # Check for errors
            error = get_error()
            if error:
                progress_frame.destroy()
                messagebox.showerror("Error", error)
                clear_error()
                on_failure()
                return

            # Check for timeout
            elapsed_ms += interval_ms
            if elapsed_ms >= timeout_sec * 1000:
                progress_frame.destroy()
                messagebox.showerror(
                    "Timeout", f"Operation timed out after {timeout_sec} seconds."
                )
                on_failure()
                return

            # Update status message with dots for activity indication
            dot_count = (elapsed_ms // 500) % 4
            dots = "." * dot_count
            current_msg = status_label.get().rstrip(".")
            status_label.set(f"{current_msg}{dots}")

            # Continue polling
            self.root.after(interval_ms, check_status)

        # Start polling
        self.root.after(interval_ms, check_status)

    def _is_registration_successful(self) -> bool:
        """Check if registration was successful."""
        registration_result = self._app_state.get_registration_result()
        return registration_result is not None and registration_result.get(
            "success", False
        )

    def _on_login_success(self) -> None:
        """Handle successful login."""
        # Switch to authenticated view
        self.authenticated_view()

    def _on_login_failure(
        self, progress_frame: ttk.Frame, status_var: tk.StringVar
    ) -> None:
        """Handle login failure."""
        if progress_frame.winfo_exists():
            progress_frame.destroy()

    def _on_registration_success(self, progress_frame: ttk.Frame) -> None:
        """Handle successful registration."""
        if progress_frame.winfo_exists():
            progress_frame.destroy()

        # Show success message
        show_message = True

        # Try to dynamically import and use ttkbootstrap's Toast
        try:
            # Access the Toast class if it exists
            import importlib

            toast_module = importlib.import_module("ttkbootstrap.toast")
            if hasattr(toast_module, "ToastNotification"):
                toast_class = getattr(toast_module, "ToastNotification")
                toast = toast_class(
                    title="Registration Successful",
                    message="Your account has been registered successfully. You can now login.",
                    duration=3000,
                )
                toast.show_toast()
                show_message = False
        except (ImportError, AttributeError, Exception):
            # Don't worry if we can't access the toast notification
            pass

        # Fallback to standard messagebox if toast failed
        if show_message:
            messagebox.showinfo(
                "Registration Successful",
                "Your account has been registered successfully. You can now login.",
            )

        # Return to login page with username auto-filled
        self.unauthenticated_view()

    def _on_registration_failure(self, progress_frame: ttk.Frame) -> None:
        """Handle registration failure."""
        if progress_frame.winfo_exists():
            progress_frame.destroy()


def main_entry() -> None:
    """
    Entry point for the Tkinter chat client application.

    Parses command-line arguments, loads configuration, sets up logging,
    and starts the Tkinter interface.
    """
    try:
        args = parse_tkinter_arguments()

        # Create configs directory if it doesn't exist
        os.makedirs("configs", exist_ok=True)

        # Load configuration with any command-line overrides
        config_path = args.config_file
        config_overrides = get_config_overrides(args)

        config = load_client_config(config_path, config_overrides)

        # Set up logging
        setup_logging(
            console_level=config.log.level,
            file_level=config.log.level,
            file_path=config.log.file_path,
            enable_file=True,
        )

        logger.info(
            f"Whisper Client starting with server target: {config.server_host}:{config.server_port}"
        )

        # Start the tkinter interface
        main(config)

    except KeyboardInterrupt:
        logger.info("Whisper Client shutdown by user (Ctrl+C)")
    except Exception as e:
        logger.error(f"Fatal error in Whisper client: {e}", exc_info=True)
        sys.exit(1)


def main(config: ClientConfig) -> None:
    app = WhisperApp(config)
    app.root.mainloop()


if __name__ == "__main__":
    main_entry()
