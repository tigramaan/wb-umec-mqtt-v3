// UMEC Agent control via systemd + polling /api/status
(function() {
  defineVirtualDevice("umec_agent", {
    title: "UMEC Agent",
    cells: {
      status:          { type: "text",  value: "unknown", readonly: true, title: "systemd state" },
      mqtt:            { type: "text",  value: "unknown", readonly: true, title: "MQTT connection" },
      ble:             { type: "text",  value: "unknown", readonly: true, title: "BLE pairing" },
      active_state:    { type: "text",  value: "unknown", readonly: true, title: "Agent data state" },
      devices_active:  { type: "value", value: 0,        readonly: true, title: "Included physical devices" },
      devices_virtual: { type: "value", value: 0,        readonly: true, title: "Included virtual devices" },
      webui:           { type: "text",  value: "http://127.0.0.1:8088", readonly: true, title: "Web UI link" },
      webui_status:    { type: "text",  value: "unknown", readonly: true, title: "Web UI enabled/disabled" },
      autostart:       { type: "switch", value: false, title: "Start after reboot" },
      start:           { type: "pushbutton" },
      stop:            { type: "pushbutton" },
      reset:           { type: "pushbutton", title: "Reset URLs/tokens" },
      webui_start:     { type: "pushbutton", title: "Enable Web UI" },
      webui_stop:      { type: "pushbutton", title: "Disable Web UI" }
    }
  });

  function updateStatus() {
    runShellCommand("systemctl is-active umec-agent || echo unknown", {
      captureOutput: true,
      exitCallback: function(code, out) {
        dev["umec_agent/status"] = (out || "").trim();
      }
    });
  }

  function updateFlagsFromApi() {
    runShellCommand("curl -s --max-time 4 http://127.0.0.1:8088/api/status", {
      captureOutput: true,
      exitCallback: function(code, out) {
        try {
          var data = JSON.parse(out || "{}");
          var mqtt = !!(data.mqtt_connected || data.cloud_connected);
          var ble_adv = !!data.ble_advertising;
          var devices = data.devices || [];
          var inc = data.included_map || {};
          var active = 0, virt = 0;
          devices.forEach(function(d){
            var id = d.id;
            var isVirt = !!d.virtual;
            var included = (id in inc) ? inc[id] : true;
            if (included) {
              if (isVirt) virt++; else active++;
            }
          });
          dev["umec_agent/mqtt"] = mqtt ? "connected" : "disconnected";
          dev["umec_agent/ble"] = ble_adv ? "ready for pairing" : "disabled";
          dev["umec_agent/active_state"] = mqtt ? "active" : "inactive";
          dev["umec_agent/devices_active"] = active;
          dev["umec_agent/devices_virtual"] = virt;
          dev["umec_agent/webui_status"] = (data.webui_enabled === false) ? "disabled" : "enabled";
        } catch(e) {
          dev["umec_agent/mqtt"] = "unknown";
          dev["umec_agent/ble"] = "unknown";
          dev["umec_agent/active_state"] = "unknown";
          dev["umec_agent/devices_active"] = 0;
          dev["umec_agent/devices_virtual"] = 0;
          dev["umec_agent/webui_status"] = "unknown";
        }
      }
    });
  }

  defineRule("umec_agent_start_btn", {
    whenChanged: "umec_agent/start",
    then: function(v) {
      if (!v) return;
      dev["umec_agent/start"] = false;
      runShellCommand("systemctl start umec-agent", {
        exitCallback: function() {
          setTimeout(updateStatus, 2000);
          setTimeout(updateFlagsFromApi, 2500);
        }
      });
    }
  });

  defineRule("umec_agent_stop_btn", {
    whenChanged: "umec_agent/stop",
    then: function(v) {
      if (!v) return;
      dev["umec_agent/stop"] = false;
      runShellCommand("systemctl stop umec-agent", {
        exitCallback: function() {
          setTimeout(updateStatus, 1000);
          setTimeout(updateFlagsFromApi, 1500);
        }
      });
    }
  });

  defineRule("umec_agent_reset_btn", {
    whenChanged: "umec_agent/reset",
    then: function(v) {
      if (!v) return;
      dev["umec_agent/reset"] = false;
      runShellCommand("curl -s -X POST http://127.0.0.1:8088/api/reset || true", {
        exitCallback: function() {
          setTimeout(updateFlagsFromApi, 2000);
        }
      });
    }
  });

  defineRule("umec_agent_webui_start_btn", {
    whenChanged: "umec_agent/webui_start",
    then: function(v) {
      if (!v) return;
      dev["umec_agent/webui_start"] = false;
      runShellCommand("curl -s -X POST http://127.0.0.1:8088/api/webui/start || true", {
        exitCallback: function() { setTimeout(updateFlagsFromApi, 1000); }
      });
    }
  });

  defineRule("umec_agent_webui_stop_btn", {
    whenChanged: "umec_agent/webui_stop",
    then: function(v) {
      if (!v) return;
      dev["umec_agent/webui_stop"] = false;
      runShellCommand("curl -s -X POST http://127.0.0.1:8088/api/webui/stop || true", {
        exitCallback: function() { setTimeout(updateFlagsFromApi, 1000); }
      });
    }
  });

  defineRule("umec_agent_autostart_reboot", {
    when: cron("@reboot"),
    then: function() {
      setTimeout(function() {
        if (dev["umec_agent/autostart"]) {
          runShellCommand("systemctl start umec-agent", {
            exitCallback: function() {
              setTimeout(updateStatus, 2000);
              setTimeout(updateFlagsFromApi, 2500);
            }
          });
        } else {
          updateStatus();
          updateFlagsFromApi();
        }
      }, 30000);
    }
  });

  setTimeout(updateStatus, 1500);
  setTimeout(updateFlagsFromApi, 2000);
  setInterval(updateFlagsFromApi, 15000);
})();
