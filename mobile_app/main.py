import json
import threading
import httpx
import flet as ft
import websockets.sync.client as ws_client


def main(page: ft.Page):
    page.title = "PharmaFlow Pro"
    page.theme_mode = ft.ThemeMode.LIGHT
    page.bgcolor = "#F4F7F6"
    page.window_width = 415
    page.window_height = 800
    page.padding = 0

    state = {
        "server_url": page.client_storage.get("server_url") or "http://127.0.0.1:8000",
        "token": None,
        "username": None,
        "full_name": None,
        "role": None,
        "ws_running": False,
        "is_rendering": False,
    }

    # Permanent Full-Width Root Container (Kabhi half nahi hoga)
    root_view = ft.Column(
        expand=True,
        spacing=0,
        horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
    )
    page.add(ft.SafeArea(root_view, expand=True))

    def show_banner(title: str, message: str, is_error: bool = False):
        bg = "#C62828" if is_error else "#00695C"
        page.snack_bar = ft.SnackBar(
            content=ft.Column(
                [
                    ft.Text(title, weight=ft.FontWeight.BOLD, color=ft.Colors.WHITE, size=14),
                    ft.Text(message, color=ft.Colors.WHITE, size=12),
                ],
                tight=True,
                spacing=2,
            ),
            bgcolor=bg,
            behavior=ft.SnackBarBehavior.FLOATING,
            duration=3500,
        )
        page.snack_bar.open = True
        page.update()

    def api_headers():
        return {"Authorization": f"Bearer {state['token']}"}

    def api_call(method: str, endpoint: str, json_data: dict | None = None, form_data: dict | None = None):
        url = f"{state['server_url'].rstrip('/')}{endpoint}"
        try:
            with httpx.Client(timeout=8.0) as client:
                if method == "GET":
                    res = client.get(url, headers=api_headers())
                elif method == "POST":
                    if form_data:
                        res = client.post(url, data=form_data)
                    else:
                        res = client.post(url, json=json_data, headers=api_headers())
                else:
                    raise ValueError("Unsupported method")

                if res.status_code in (200, 201):
                    return True, res.json()
                else:
                    detail = res.json().get("detail", "Request failed")
                    return False, str(detail)
        except Exception as e:
            return False, f"Server unreachable ({e})"

    def start_ws_listener():
        state["ws_running"] = True
        ws_base = state["server_url"].rstrip("/").replace("http://", "ws://").replace("https://", "wss://")
        ws_url = f"{ws_base}/ws/{state['role']}?token={state['token']}"

        def _listen():
            try:
                with ws_client.connect(ws_url) as websocket:
                    while state["ws_running"]:
                        raw_msg = websocket.recv()
                        data = json.loads(raw_msg)

                        def _on_msg(d=data):
                            show_banner(f"🔔 {d.get('title', 'New Update')}", d.get("message", ""))
                            render_dashboard()

                        page.run_thread(_on_msg)
            except Exception:
                pass

        threading.Thread(target=_listen, daemon=True).start()

    def logout(e=None):
        state["ws_running"] = False
        state["token"] = None
        state["role"] = None
        render_login()

    def open_server_settings(e):
        ip_field = ft.TextField(
            label="Local Wi-Fi Server URL",
            value=state["server_url"],
            hint_text="http://192.168.1.15:8000",
            border_radius=12,
        )

        def save_ip(ev):
            new_url = ip_field.value.strip()
            if new_url:
                state["server_url"] = new_url
                page.client_storage.set("server_url", new_url)
                dialog.open = False
                show_banner("Server Updated", f"Connected target: {new_url}")
                page.update()

        dialog = ft.AlertDialog(
            title=ft.Text("Network Server Setup", weight=ft.FontWeight.BOLD),
            content=ft.Column(
                [
                    ft.Text("Enter your office host PC IP address:", size=12, color="#546E7A"),
                    ip_field,
                ],
                tight=True,
                spacing=10,
            ),
            actions=[
                ft.TextButton("Cancel", on_click=lambda ev: setattr(dialog, "open", False) or page.update()),
                ft.ElevatedButton("Save IP", bgcolor="#00695C", color=ft.Colors.WHITE, on_click=save_ip),
            ],
        )
        page.overlay.append(dialog)
        dialog.open = True
        page.update()

    # ==========================================
    # 1. CLEAN MODERN LOGIN SCREEN
    # ==========================================
    def render_login():
        user_input = ft.TextField(
            label="Employee Username",
            hint_text="e.g. store1, prod1, sales1",
            prefix_icon=ft.Icons.PERSON_OUTLINE,
            border_radius=12,
            bgcolor=ft.Colors.WHITE,
        )
        pass_input = ft.TextField(
            label="Password",
            password=True,
            can_reveal_password=True,
            prefix_icon=ft.Icons.LOCK_OUTLINE,
            border_radius=12,
            bgcolor=ft.Colors.WHITE,
        )
        loading = ft.ProgressRing(visible=False, width=22, height=22, color="#00695C")

        def handle_login(e):
            if not user_input.value or not pass_input.value:
                show_banner("Required", "Please enter both username and password.", is_error=True)
                return

            e.control.disabled = True
            loading.visible = True
            page.update()

            ok, resp = api_call(
                "POST",
                "/auth/login",
                form_data={"username": user_input.value.strip(), "password": pass_input.value.strip()},
            )
            loading.visible = False
            e.control.disabled = False

            if ok:
                state["token"] = resp["access_token"]
                state["username"] = resp["username"]
                state["full_name"] = resp["full_name"]
                state["role"] = resp["role"]
                start_ws_listener()
                show_banner("Welcome Back", f"{state['full_name']} • {state['role'].upper()} Portal")
                render_dashboard()
            else:
                show_banner("Login Failed", resp, is_error=True)
                page.update()

        top_bar = ft.Container(
            padding=ft.padding.only(top=12, right=16, left=16),
            content=ft.Row(
                [
                    ft.Container(
                        bgcolor="#E0F2F1",
                        padding=ft.padding.symmetric(horizontal=10, vertical=4),
                        border_radius=20,
                        content=ft.Row(
                            [
                                ft.Icon(ft.Icons.WIFI_LOCK, size=14, color="#00695C"),
                                ft.Text("LAN Offline Mode", size=11, color="#00695C", weight=ft.FontWeight.W_600),
                            ],
                            spacing=4,
                        ),
                    ),
                    ft.IconButton(
                        icon=ft.Icons.SETTINGS_OUTLINED,
                        icon_color="#455A64",
                        tooltip="Configure Local Server IP",
                        on_click=open_server_settings,
                    ),
                ],
                alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
            ),
        )

        hero_section = ft.Container(
            padding=ft.padding.symmetric(horizontal=24, vertical=16),
            content=ft.Column(
                [
                    ft.Container(
                        width=76,
                        height=76,
                        bgcolor="#00695C",
                        border_radius=22,
                        alignment=ft.alignment.center,
                        content=ft.Icon(ft.Icons.MEDICATION_LIQUID, size=42, color=ft.Colors.WHITE),
                    ),
                    ft.Text("PharmaFlow", size=28, weight=ft.FontWeight.BOLD, color="#102A43"),
                    ft.Text(
                        "Sign in with your department credentials",
                        size=13,
                        color="#627D98",
                        text_align=ft.TextAlign.CENTER,
                    ),
                ],
                horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                spacing=8,
            ),
        )

        form_card = ft.Container(
            margin=ft.margin.symmetric(horizontal=20),
            padding=24,
            bgcolor=ft.Colors.WHITE,
            border_radius=20,
            shadow=ft.BoxShadow(blur_radius=18, color="#1A000000", offset=ft.Offset(0, 6)),
            content=ft.Column(
                [
                    user_input,
                    pass_input,
                    ft.Container(height=6),
                    ft.Row(
                        [
                            ft.ElevatedButton(
                                "Sign In",
                                icon=ft.Icons.ARROW_FORWARD_ROUNDED,
                                bgcolor="#00695C",
                                color=ft.Colors.WHITE,
                                height=50,
                                expand=True,
                                style=ft.ButtonStyle(shape=ft.RoundedRectangleBorder(radius=12)),
                                on_click=handle_login,
                            ),
                            loading,
                        ]
                    ),
                ],
                spacing=14,
            ),
        )

        root_view.controls = [
            ft.Column(
                [top_bar, hero_section, form_card],
                horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
                scroll=ft.ScrollMode.AUTO,
                expand=True,
            )
        ]
        page.update()

    # ==========================================
    # 2. ROLE-SPECIFIC MODERN CARDS
    # ==========================================
    def stage_badge(stage: str):
        colors = {
            "material_received": ("#E3F2FD", "#1565C0"),
            "material_approved": ("#EDE7F6", "#4527A0"),
            "production_done": ("#FFF3E0", "#E65100"),
            "packing_done": ("#E0F2F1", "#00695C"),
            "order_locked": ("#FCE4EC", "#AD1457"),
            "payment_confirmed": ("#E8F5E9", "#2E7D32"),
            "in_transit": ("#E1F5FE", "#0277BD"),
            "delivered": ("#ECEFF1", "#37474F"),
        }
        bg, fg = colors.get(stage, ("#ECEFF1", "#37474F"))
        return ft.Container(
            bgcolor=bg,
            padding=ft.padding.symmetric(horizontal=10, vertical=4),
            border_radius=20,
            content=ft.Text(stage.replace("_", " ").upper(), size=10, weight=ft.FontWeight.BOLD, color=fg),
        )

    def build_batch_card(b: dict):
        role = state["role"]
        b_no = b["batch_number"]

        items = [
            ft.Row(
                [
                    ft.Row(
                        [
                            ft.Icon(ft.Icons.QR_CODE_2, size=18, color="#00695C"),
                            ft.Text(b_no, weight=ft.FontWeight.BOLD, size=16, color="#102A43"),
                        ],
                        spacing=6,
                    ),
                    stage_badge(b["current_stage"]),
                ],
                alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
            ),
            ft.Divider(height=8, color="#ECEFF1"),
            ft.Text(f"Material: {b['material_name']}  •  {b['quantity']} {b['unit']}", size=13, weight=ft.FontWeight.W_500, color="#334E68"),
            ft.Text(f"Received: {b['arrival_date']}", size=12, color="#829AB1"),
        ]

        if role == "store":
            def approve_mat(e, batch_id=b_no):
                e.control.disabled = True
                page.update()
                ok, res = api_call("POST", f"/workflow/store/{batch_id}/approve")
                show_banner("Approved" if ok else "Error", f"Batch {batch_id} moved to Production" if ok else res, not ok)
                render_dashboard()

            items.append(
                ft.ElevatedButton(
                    "Verify & Approve Material",
                    icon=ft.Icons.CHECK_CIRCLE_OUTLINE,
                    bgcolor="#2E7D32",
                    color=ft.Colors.WHITE,
                    height=44,
                    style=ft.ButtonStyle(shape=ft.RoundedRectangleBorder(radius=10)),
                    on_click=approve_mat,
                )
            )

        elif role == "production":
            prod_name = ft.TextField(label="Finished Product Name", hint_text="e.g. Paracetamol 500mg Tablet", dense=True, border_radius=10)
            mfg_in = ft.TextField(label="Mfg Date", value="2026-12-09", dense=True, border_radius=10)
            exp_in = ft.TextField(label="Expiry Date", value="2028-12-08", dense=True, border_radius=10)

            def complete_prod(e, batch_id=b_no):
                if not prod_name.value:
                    show_banner("Required", "Enter product name first", True)
                    return
                e.control.disabled = True
                page.update()
                ok, res = api_call(
                    "POST",
                    f"/workflow/production/{batch_id}/complete",
                    {"product_name": prod_name.value, "mfg_date": mfg_in.value, "expiry_date": exp_in.value},
                )
                show_banner("Production Done" if ok else "Error", "Sent to Packing with SOP" if ok else res, not ok)
                render_dashboard()

            items.extend([
                prod_name,
                ft.Row([ft.Container(mfg_in, expand=True), ft.Container(exp_in, expand=True)], spacing=8),
                ft.ElevatedButton(
                    "Complete Production",
                    icon=ft.Icons.PRECISION_MANUFACTURING,
                    bgcolor="#3949AB",
                    color=ft.Colors.WHITE,
                    height=44,
                    style=ft.ButtonStyle(shape=ft.RoundedRectangleBorder(radius=10)),
                    on_click=complete_prod,
                ),
            ])

        elif role == "packing":
            items.extend([
                ft.Text(f"Product: {b.get('product_name')}", weight=ft.FontWeight.BOLD, size=14, color="#102A43"),
                ft.Container(
                    bgcolor="#FFF8E1",
                    border=ft.border.all(1, "#FFE082"),
                    padding=12,
                    border_radius=12,
                    content=ft.Column(
                        [
                            ft.Text("PACKING SOP INSTRUCTIONS", size=11, weight=ft.FontWeight.BOLD, color="#F57F17"),
                            ft.Text(b.get("packing_sop") or "", size=12, color="#4E342E"),
                        ],
                        spacing=4,
                    ),
                ),
            ])

            def complete_pack(e, batch_id=b_no):
                e.control.disabled = True
                page.update()
                ok, res = api_call("POST", f"/workflow/packing/{batch_id}/complete")
                show_banner("Packing Completed" if ok else "Error", "Sales notified with auto-calculated rate" if ok else res, not ok)
                render_dashboard()

            items.append(
                ft.ElevatedButton(
                    "Mark Packing Complete",
                    icon=ft.Icons.INVENTORY_2_OUTLINED,
                    bgcolor="#EF6C00",
                    color=ft.Colors.WHITE,
                    height=44,
                    style=ft.ButtonStyle(shape=ft.RoundedRectangleBorder(radius=10)),
                    on_click=complete_pack,
                )
            )

        elif role == "sales":
            items.extend([
                ft.Container(
                    bgcolor="#E0F2F1",
                    padding=10,
                    border_radius=10,
                    content=ft.Row(
                        [
                            ft.Text(b.get("product_name") or "", weight=ft.FontWeight.BOLD, color="#004D40", expand=True),
                            ft.Text(f"₹{b.get('unit_price')}/unit", weight=ft.FontWeight.BOLD, size=15, color="#00695C"),
                        ]
                    ),
                ),
                ft.Text(f"Mfg: {b.get('mfg_date')}  |  Exp: {b.get('expiry_date')}", size=12, color="#486581"),
                ft.Container(
                    bgcolor="#F0F4F8",
                    padding=10,
                    border_radius=10,
                    content=ft.Text(f"Next Steps:\n{b.get('sales_next_steps')}", size=11, color="#334E68"),
                ),
            ])
            client_in = ft.TextField(label="Client / Hospital Name", dense=True, border_radius=10)
            qty_in = ft.TextField(label=f"Order Qty (Available: {b['quantity']})", dense=True, border_radius=10)
            addr_in = ft.TextField(label="Delivery Address", dense=True, border_radius=10)

            def lock_order(e, batch_id=b_no):
                try:
                    qty_val = float(qty_in.value)
                except Exception:
                    show_banner("Invalid Qty", "Please enter a valid number", True)
                    return
                e.control.disabled = True
                page.update()
                ok, res = api_call(
                    "POST",
                    f"/workflow/sales/{batch_id}/lock-order",
                    {"client_name": client_in.value, "order_quantity": qty_val, "delivery_address": addr_in.value},
                )
                show_banner("Order Locked" if ok else "Error", "Sent to Accounts for payment check" if ok else res, not ok)
                render_dashboard()

            items.extend([
                client_in,
                qty_in,
                addr_in,
                ft.ElevatedButton(
                    "Lock Client Order",
                    icon=ft.Icons.LOCK_CLOCK,
                    bgcolor="#00695C",
                    color=ft.Colors.WHITE,
                    height=44,
                    style=ft.ButtonStyle(shape=ft.RoundedRectangleBorder(radius=10)),
                    on_click=lock_order,
                ),
            ])

        elif role == "accounts":
            items.extend([
                ft.Text(f"Client: {b.get('client_name')}", weight=ft.FontWeight.BOLD, size=14),
                ft.Container(
                    bgcolor="#E8F5E9",
                    padding=12,
                    border_radius=10,
                    content=ft.Row(
                        [
                            ft.Text(f"Qty: {b.get('order_quantity')}", size=13, color="#1B5E20"),
                            ft.Text(f"Invoice: ₹{b.get('total_amount')}", weight=ft.FontWeight.BOLD, size=16, color="#1B5E20"),
                        ],
                        alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                    ),
                ),
            ])

            def confirm_pay(e, batch_id=b_no):
                e.control.disabled = True
                page.update()
                ok, res = api_call("POST", f"/workflow/accounts/{batch_id}/confirm-payment")
                show_banner("Payment Verified" if ok else "Error", f"Dispatch unlocked for {batch_id}" if ok else res, not ok)
                render_dashboard()

            items.append(
                ft.ElevatedButton(
                    "Confirm Payment Received",
                    icon=ft.Icons.VERIFIED_OUTLINED,
                    bgcolor="#2E7D32",
                    color=ft.Colors.WHITE,
                    height=44,
                    style=ft.ButtonStyle(shape=ft.RoundedRectangleBorder(radius=10)),
                    on_click=confirm_pay,
                )
            )

        elif role == "dispatch":
            items.extend([
                ft.Text(f"Client: {b.get('client_name')}  •  Payment Verified ✅", weight=ft.FontWeight.BOLD, color="#2E7D32"),
                ft.Text(f"Drop Address: {b.get('delivery_address')}", size=12, color="#334E68"),
            ])
            if b["current_stage"] == "payment_confirmed":
                veh_in = ft.TextField(label="Vehicle / LR Number", hint_text="GJ-06-XX-1234", dense=True, border_radius=10)
                dt_in = ft.TextField(label="Dispatch Date & Time", value="2026-12-10 11:30 AM", dense=True, border_radius=10)

                def start_disp(e, batch_id=b_no):
                    e.control.disabled = True
                    page.update()
                    ok, res = api_call(
                        "POST",
                        f"/workflow/dispatch/{batch_id}/start",
                        {"vehicle_number": veh_in.value, "dispatch_datetime": dt_in.value},
                    )
                    show_banner("Dispatched" if ok else "Error", f"Vehicle {veh_in.value} on route" if ok else res, not ok)
                    render_dashboard()

                items.extend([
                    veh_in,
                    dt_in,
                    ft.ElevatedButton(
                        "Start Dispatch",
                        icon=ft.Icons.LOCAL_SHIPPING_OUTLINED,
                        bgcolor="#1565C0",
                        color=ft.Colors.WHITE,
                        height=44,
                        style=ft.ButtonStyle(shape=ft.RoundedRectangleBorder(radius=10)),
                        on_click=start_disp,
                    ),
                ])
            else:
                def mark_deliv(e, batch_id=b_no):
                    e.control.disabled = True
                    page.update()
                    ok, res = api_call("POST", f"/workflow/dispatch/{batch_id}/deliver")
                    show_banner("Delivered" if ok else "Error", f"Batch {batch_id} delivered!" if ok else res, not ok)
                    render_dashboard()

                items.append(
                    ft.ElevatedButton(
                        "Mark Delivered / Completed",
                        icon=ft.Icons.DONE_ALL,
                        bgcolor="#2E7D32",
                        color=ft.Colors.WHITE,
                        height=44,
                        style=ft.ButtonStyle(shape=ft.RoundedRectangleBorder(radius=10)),
                        on_click=mark_deliv,
                    )
                )

        elif role == "admin":
            items.extend([
                ft.Text(f"Product: {b.get('product_name') or 'Pending'}  •  Client: {b.get('client_name') or 'N/A'}", size=12, color="#334E68"),
                ft.Text(f"Total: ₹{b.get('total_amount')}  •  Paid: {'Yes ✅' if b.get('payment_confirmed') else 'No ⏳'}", size=12, weight=ft.FontWeight.BOLD),
            ])

        return ft.Container(
            padding=16,
            bgcolor=ft.Colors.WHITE,
            border_radius=16,
            shadow=ft.BoxShadow(blur_radius=10, color="#12000000", offset=ft.Offset(0, 3)),
            content=ft.Column(items, spacing=10, horizontal_alignment=ft.CrossAxisAlignment.STRETCH),
        )

    def render_dashboard():
        if state["is_rendering"] or not state["role"]:
            return
        state["is_rendering"] = True

        try:
            header = ft.Container(
                bgcolor="#00695C",
                padding=ft.padding.symmetric(horizontal=18, vertical=14),
                border_radius=ft.border_radius.only(bottom_left=20, bottom_right=20),
                content=ft.Row(
                    [
                        ft.Column(
                            [
                                ft.Text(f"{state['role'].upper()} WORKSPACE", color=ft.Colors.WHITE, weight=ft.FontWeight.BOLD, size=17),
                                ft.Text(state["full_name"], color="#B2DFDB", size=12),
                            ],
                            spacing=2,
                        ),
                        ft.Row(
                            [
                                ft.IconButton(ft.Icons.REFRESH_ROUNDED, icon_color=ft.Colors.WHITE, tooltip="Refresh", on_click=lambda e: render_dashboard()),
                                ft.IconButton(ft.Icons.LOGOUT_ROUNDED, icon_color="#FFE082", tooltip="Logout", on_click=logout),
                            ],
                            spacing=0,
                        ),
                    ],
                    alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                ),
            )

            task_list = ft.Column(
                spacing=12,
                scroll=ft.ScrollMode.AUTO,
                expand=True,
                horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
            )

            def open_add_material_dialog(e):
                b_in = ft.TextField(label="Batch Number", hint_text="RM-2026-201", border_radius=10)
                m_in = ft.TextField(label="Material Name", hint_text="Paracetamol IP", border_radius=10)
                q_in = ft.TextField(label="Quantity", hint_text="150", border_radius=10)
                u_in = ft.TextField(label="Unit", value="kg", border_radius=10)
                d_in = ft.TextField(label="Arrival Date", value="2026-12-08", border_radius=10)

                def submit_mat(ev):
                    try:
                        qty_val = float(q_in.value)
                    except Exception:
                        show_banner("Invalid Qty", "Quantity must be a number", True)
                        return

                    ok_m, res_m = api_call(
                        "POST",
                        "/workflow/store/material",
                        {
                            "batch_number": b_in.value.strip(),
                            "material_name": m_in.value.strip(),
                            "quantity": qty_val,
                            "unit": u_in.value.strip(),
                            "arrival_date": d_in.value.strip(),
                        },
                    )
                    dlg.open = False
                    show_banner("Added" if ok_m else "Error", f"Batch {b_in.value} added!" if ok_m else res_m, not ok_m)
                    render_dashboard()

                dlg = ft.AlertDialog(
                    title=ft.Text("Add Raw Material", weight=ft.FontWeight.BOLD),
                    content=ft.Column([b_in, m_in, q_in, u_in, d_in], tight=True, spacing=8),
                    actions=[
                        ft.TextButton("Cancel", on_click=lambda ev: setattr(dlg, "open", False) or page.update()),
                        ft.ElevatedButton("Save Material", bgcolor="#00695C", color=ft.Colors.WHITE, on_click=submit_mat),
                    ],
                )
                page.overlay.append(dlg)
                dlg.open = True
                page.update()

            if state["role"] == "store":
                task_list.controls.append(
                    ft.ElevatedButton(
                        "+ Add Material Manually",
                        icon=ft.Icons.ADD_CIRCLE_OUTLINE,
                        bgcolor="#00695C",
                        color=ft.Colors.WHITE,
                        height=44,
                        style=ft.ButtonStyle(shape=ft.RoundedRectangleBorder(radius=12)),
                        on_click=open_add_material_dialog,
                    )
                )

            ok, batches = api_call("GET", "/workflow/batches")

            if not ok:
                task_list.controls.append(ft.Text(f"Connection Issue: {batches}", color="#C62828"))
            elif len(batches) == 0:
                task_list.controls.append(
                    ft.Container(
                        padding=40,
                        alignment=ft.alignment.center,
                        content=ft.Column(
                            [
                                ft.Icon(ft.Icons.TASK_ALT_ROUNDED, size=54, color="#B0BEC5"),
                                ft.Text("All caught up!", size=16, weight=ft.FontWeight.BOLD, color="#546E7A"),
                                ft.Text("No pending tasks for your department.", size=12, color="#90A4AE"),
                            ],
                            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                            spacing=6,
                        ),
                    )
                )
            else:
                for b in batches:
                    task_list.controls.append(build_batch_card(b))

            body = ft.Container(padding=14, content=task_list, expand=True)
            root_view.controls = [header, body]
            page.update()
        finally:
            state["is_rendering"] = False

    render_login()


if __name__ == "__main__":
    ft.app(target=main)