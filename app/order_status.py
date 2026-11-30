
"""Centralizes order status changes and validates them before updating the database.

Kitchen, dining room, cashier, and customer actions should call
change_status; they should not update the commandes table directly.
"""

import logging

import psycopg2.errors as pgerr
from fastapi import HTTPException


logger = logging.getLogger(__name__)


# Anonymous callers represent a customer canceling through a tracking link.
# Routers must look up the order using its `suivi_token` before calling this code.
CLIENT = {"id": None, "role": "client"}

TOUS_MODES = ("sur_place", "a_emporter")


# Maps (current status, next status) to the roles and order modes that allow the change.
TRANSITIONS = {
    ("recue", "en_preparation"): (("cuisinier",), TOUS_MODES),
    ("en_preparation", "prete"): (("cuisinier",), TOUS_MODES),
    ("prete", "servie"): (("serveur",), TOUS_MODES),
    ("recue", "annulee"): (("client", "caissier"), TOUS_MODES),
}

STATUTS_FR = {
    "recue": "reçue",
    "en_preparation": "en préparation",
    "prete": "prête",
    "servie": "servie",
    "annulee": "annulée",
    "remboursee": "remboursée",
}

MODES_FR = {
    "sur_place": "sur place",
    "a_emporter": "à emporter",
}


def change_status(cur, order_id: int, new_status: str, actor: dict) -> dict:
    """Change an order's status on behalf of an actor.

    Returns:
        {
            id,
            numero,
            mode,
            ancien_statut,
            statut,
            paiement_statut
        }

    Cancelling an online-paid order also marks its payment as refunded.
    """

    if new_status not in {target for _, target in TRANSITIONS}:
        raise HTTPException(422, "Statut demandé invalide")

    roles_vers_cible = {
        role
        for (_, target), (roles, _) in TRANSITIONS.items()
        if target == new_status
        for role in roles
    }

    # Check authorization before reading the order.
    if actor["role"] not in roles_vers_cible:
        raise HTTPException(403, "Accès refusé pour votre rôle")

    # FOR UPDATE prevents simultaneous requests from applying the same transition twice.
    cur.execute(
        """
        SELECT
            id,
            numero,
            mode::text AS mode,
            statut::text AS statut,
            paiement_statut::text AS paiement_statut
        FROM commandes
        WHERE id = %s
        FOR UPDATE
        """,
        (order_id,),
    )

    order = cur.fetchone()

    if not order:
        raise HTTPException(404, "Commande introuvable")

    rule = TRANSITIONS.get((order["statut"], new_status))

    if rule is None:
        if new_status == "annulee":
            raise HTTPException(
                409,
                "Seules les commandes « reçues » peuvent être annulées",
            )

        raise HTTPException(
            409,
            f"Changement impossible : la commande est "
            f"{STATUTS_FR[order['statut']]}, "
            f"elle ne peut pas passer à « {STATUTS_FR[new_status]} »",
        )

    roles, modes = rule

    if actor["role"] not in roles:
        raise HTTPException(403, "Accès refusé pour votre rôle")

    if order["mode"] not in modes:
        raise HTTPException(
            409,
            f"Cette étape ne s'applique pas à une commande en mode "
            f"« {MODES_FR[order['mode']]} »",
        )

    sets = ["statut = %s"]
    values = [new_status]

    # Online payment is refunded when an eligible order is cancelled.
    if new_status == "annulee" and order["paiement_statut"] == "paye":
        sets.append("paiement_statut = 'rembourse'")

    # The SQL trigger reads the actor ID for this transaction.
    cur.execute(
        "SELECT set_config('app.employe_id', %s, true)",
        ("" if actor.get("id") is None else str(actor["id"]),),
    )

    try:
        cur.execute(
            f"""
            UPDATE commandes
            SET {', '.join(sets)}
            WHERE id = %s
            RETURNING
                id,
                numero,
                mode::text AS mode,
                statut::text AS statut,
                paiement_statut::text AS paiement_statut
            """,
            (*values, order_id),
        )

    except pgerr.RaiseException as e:
        raise HTTPException(
            409,
            e.diag.message_primary or "Changement refusé",
        )

    row = cur.fetchone()
    row["ancien_statut"] = order["statut"]

    # Log successful status transitions without exposing customer information.
    logger.info(
        "Order status changed order_id=%s old_status=%s "
        "new_status=%s actor_role=%s actor_id=%s",
        row["id"],
        order["statut"],
        new_status,
        actor.get("role"),
        actor.get("id"),
    )

    return row
