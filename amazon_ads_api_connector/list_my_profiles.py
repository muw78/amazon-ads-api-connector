import httpx

from .amazon_regions import Region


def list_my_profiles(creds: dict, region: Region) -> list:
    """
    List the profiles associated with the given Amazon Advertising API credentials and region.

    Args:
        creds (dict): A dictionary containing the refresh_token, client_id, and client_secret.
        region (Region): The Amazon region to use for the API request.

    Returns:
        list: A list of profiles retrieved from the Amazon Advertising API.
    """

    refresh_token = creds["refresh_token"]
    client_id = creds["client_id"]
    client_secret = creds["client_secret"]
    authorization_url = region.value["authorization_url"]
    api_url = region.value["url"]

    res = httpx.post(
        authorization_url,
        data={
            "grant_type": "refresh_token",
            "refresh_token": refresh_token,
            "client_id": client_id,
            "client_secret": client_secret,
        },
    )
    res.raise_for_status()

    access_token = res.json()["access_token"]

    headers = {
        "Amazon-Advertising-API-ClientId": client_id,
        "Authorization": f"Bearer {access_token}",
    }

    res = httpx.get(f"{api_url}/v2/profiles", headers=headers)
    res.raise_for_status()

    return res.json()
