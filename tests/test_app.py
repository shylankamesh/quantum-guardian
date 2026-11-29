from pathlib import Path

import app
from streamlit.testing.v1 import AppTest

ROOT = Path(__file__).resolve().parents[1]


def test_app_imports():
    assert callable(app.main)


def test_streamlit_missions_and_navigation():
    run = AppTest.from_file(str(ROOT / "app.py"), default_timeout=30).run()
    assert not run.exception
    run.button[0].click().run()
    assert not run.exception
    assert run.selectbox(key="mission").value == app.MISSIONS[0]
    run.button[0].click().run()
    assert not run.exception
    assert app.MISSIONS[0] in run.session_state["completed"]

    for index, key in ((1, "detective"), (2, "recovery")):
        run.selectbox(key="mission").set_value(app.MISSIONS[index]).run()
        run.button(key=f"new_{key}").click().run()
        assert not run.exception
        assert all("Hidden fault revealed" not in value.value for value in [*run.success, *run.warning])
        round_data = run.session_state[f"{key}_round"]
        serial = run.session_state[f"{key}_serial"]
        run.radio(key=f"action_{key}_{serial}").set_value(round_data.hidden_error)
        run.button(key=f"resolve_{key}").click().run()
        assert not run.exception
        assert "Hidden fault revealed" in run.success[0].value
        if index == 2:
            assert run.metric[0].value == "100.00%"

    run.selectbox(key="mission").set_value(app.MISSIONS[3]).run()
    run.button(key="commander_run").click().run()
    assert not run.exception
    assert "Recommended defense" in run.success[0].value
    run.radio(key="commander_assignment").set_value("Protect a Bell payload").run()
    run.number_input(key="space_qubits").set_value(2)
    run.selectbox(key="assignment_placement").set_value("Full span")
    run.button(key="space_run").click().run()
    assert not run.exception
    assert "Recommended placement · Unchecked" in run.success[0].value
    assert "Your placement is ineligible" in run.warning[0].value

    for page in app.PAGES[2:]:
        run.radio(key="page").set_value(page).run()
        assert not run.exception, page
