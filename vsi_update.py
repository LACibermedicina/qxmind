#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Painel de atualização. O app NÃO se atualiza: ele só deixa um pedido ("check" ou "apply") numa pasta de dados; um serviço do sistema
(deploy/qxmind-update.sh, com repositório e branch fixos em /etc/qxmind/update.conf) confere, faz backup, instala e desfaz se algo falhar."""
import json, os, time


def build(H):
    d = os.path.join(H.DATA, "update")

    def status():
        try:
            st = json.load(open(os.path.join(d, "status.json"), encoding="utf-8"))
        except (OSError, ValueError):
            st = {}
        return dict(st, managed=os.path.exists(os.path.join(d, "enabled")), waiting=os.path.exists(os.path.join(d, "request")), running_version=H.VERSION)

    def r_get(r):
        H.need(r, "adm")
        return status()

    def r_post(r):
        H.need(r, "adm")
        act = r.json().get("action")
        if act not in ("check", "apply"):
            raise H.ApiError(400, "Ação inválida")
        if not status()["managed"]:
            raise H.ApiError(409, "A atualização pelo painel não está ativa neste servidor (instale com deploy-vps.sh)")
        tmp = os.path.join(d, ".request.tmp")
        with open(tmp, "w") as f:
            f.write(act + "\n")
        os.replace(tmp, os.path.join(d, "request"))
        H.log_event(r.conn, r.user["id"], "atualização", "", "pedido: " + act)
        r.conn.commit()
        return dict(status(), asked=time.time())
    return [("GET", r"/api/admin/update", r_get, True), ("POST", r"/api/admin/update", r_post, True)]
