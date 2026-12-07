import json
import gzip

from typing import Literal

import httpx

from .reports import Report
from .amazon_regions import Region

StateValue = Literal["ENABLED", "PAUSED", "ARCHIVED"]
MatchTypeValue = Literal["BROAD", "EXACT", "OTHER", "PHRASE"]


class AmazonAdsAPIConnector:
    """
    AmazonAdsAPIConnector is a wrapper for the Amazon Advertising API.
    It covers the most important endpoints to manage sponsored products campaigns.
    It also provides methods for authentication, pagination and report creation.
    """

    def __init__(
        self,
        creds: dict,
        region: Region,
    ) -> None:
        """
        Args:
            creds (dict): A dictionary containing the credentials for the API including the client_id, client_secret, refresh_token and profile_id.
            region (Region): The region of your Amazon account. Possible values are Region.NA, Region.EU and Region.FE.
        """
        self.creds = creds
        self.base_url = region.value["url"]
        self.authorization_url = region.value["authorization_url"]
        self.refresh_access_token()

    def refresh_access_token(
        self,
    ) -> dict:
        """
        Refreshes the access token and the refresh token.

        Returns:
            dict: The response from the API.
        """
        payload = {
            "grant_type": "refresh_token",
            "refresh_token": self.creds["refresh_token"],
            "client_id": self.creds["client_id"],
            "client_secret": self.creds["client_secret"],
        }
        response = httpx.post(self.authorization_url, data=payload)
        response.raise_for_status()
        result = response.json()
        self.creds["access_token"] = result["access_token"]
        self.creds["refresh_token"] = result["refresh_token"]
        return result

    def _get_headers(
        self,
        content_type: str,
    ) -> dict:
        """
        Method to get the headers for the API requests.

        Args:
            content_type (str): The content type of the request.

        Returns:
            dict: The headers for the request.
        """
        return {
            "Amazon-Advertising-API-ClientId": self.creds["client_id"],
            "Authorization": f"Bearer {self.creds['access_token']}",
            "Amazon-Advertising-API-Scope": self.creds["profile_id"],
            "Accept": content_type,
            "Content-Type": content_type,
        }

    @staticmethod
    def _to_list(val: list | str | dict) -> list:
        return [val] if isinstance(val, (str, dict)) else val

    def _request_api(
        self,
        method: str,
        url: str,
        headers: dict,
        payload: dict,
    ) -> dict | list:
        """
        Method to make the API requests.

        Args:
            method (str): The method of the request.
            url (str): The url of the request.
            headers (dict): The headers of the request.
            payload (dict): The payload of the request.

        Returns:
            dict | list: The response from the API.
        """
        response = httpx.request(
            method,
            url,
            headers=headers,
            json=payload,
        )
        if response.status_code == 401:
            self.refresh_access_token()
            headers = self._get_headers(headers["Content-Type"])
            response = httpx.request(
                method,
                url,
                headers=headers,
                json=payload,
            )
        if response.status_code in [200, 207]:
            return response.json()
        else:
            raise Exception(response.text)

    def _paginate(
        self,
        method: str,
        url: str,
        headers: dict,
        payload: dict,
        results_name: str,
    ) -> list:
        """
        Method to return lists of results and to paginate in case the results are longer than the maximum page size for the given endpoint.

        Args:
            method (str): The method of the request.
            url (str): The url of the request.
            headers (dict): The headers of the request.
            payload (dict): The payload of the request.
            results_name (str): The name of the results in the response.

        Returns:
            list: The list of results.
        """
        results = []
        while True:
            response = self._request_api(
                method,
                url,
                headers,
                payload,
            )
            if isinstance(response, dict):
                results.extend(response[results_name])
                if "nextToken" in response:
                    payload["nextToken"] = response["nextToken"]
                else:
                    break
            else:
                break
        return results

    def list_campaigns(
        self,
        states: list[StateValue] = ["ENABLED", "PAUSED", "ARCHIVED"],
        include_extended_data_fields: bool = False,
        name_contains: list | str = [""],
    ) -> list:
        """
        Method to list campaigns.

        Args:
            states (list, optional): The states of the campaigns to be listed. Defaults to ["ENABLED", "PAUSED", "ARCHIVED"].
            include_extended_data_fields (bool, optional): Whether to include extended data fields. Defaults to False.
            name_contains (list | str, optional): The strings the campaign names should contain. Defaults to [""].

        Returns:
            list: The list of campaigns.
        """
        name_contains = self._to_list(name_contains)

        url = f"{self.base_url}/sp/campaigns/list"
        payload = {
            "includeExtendedDataFields": include_extended_data_fields,
            "stateFilter": {"include": states},
            "nameFilter": {
                "queryTermMatchType": "BROAD_MATCH",
                "include": name_contains,
            },
        }
        headers = self._get_headers("application/vnd.spCampaign.v3+json")
        return self._paginate("POST", url, headers, payload, "campaigns")

    def create_campaigns(
        self,
        campaigns: list | dict,
    ) -> dict:
        """
        Method to create campaigns.

        Args:
            campaigns (list | dict): The campaigns to be created.
            For more information on the structure of the campaigns, see
            https://advertising.amazon.com/API/docs/en-us/sponsored-products/3-0/openapi/prod#tag/Campaigns/operation/CreateSponsoredProductsCampaigns

        Returns:
            dict: The response from the API.
        """
        campaigns = self._to_list(campaigns)

        url = f"{self.base_url}/sp/campaigns"
        payload = {
            "campaigns": campaigns,
        }
        headers = self._get_headers("application/vnd.spCampaign.v3+json")
        return self._request_api(
            "POST",
            url,
            headers,
            payload,
        )

    def update_campaigns(
        self,
        campaigns: list | dict,
    ) -> dict:
        """
        Method to update campaigns.

        Args:
            campaigns (list | dict): The campaigns to be updated.
            For more information on the structure of the campaigns, see
            https://advertising.amazon.com/API/docs/en-us/sponsored-products/3-0/openapi/prod#tag/Campaigns/operation/UpdateSponsoredProductsCampaigns

        Returns:
            dict: The response from the API.
        """
        campaigns = self._to_list(campaigns)

        url = f"{self.base_url}/sp/campaigns"
        payload = {
            "campaigns": campaigns,
        }
        headers = self._get_headers("application/vnd.spCampaign.v3+json")
        return self._request_api(
            "PUT",
            url,
            headers,
            payload,
        )

    def delete_campaigns(
        self,
        campaign_ids: list | str,
    ) -> dict:
        """
        Method to delete campaigns.

        Args:
            campaign_ids (list | str): The ids of the campaigns to be deleted.

        Returns:
            dict: The response from the API.
        """
        campaign_ids = self._to_list(campaign_ids)

        url = f"{self.base_url}/sp/campaigns/delete"
        payload = {
            "campaignIdFilter": {
                "include": campaign_ids,
            }
        }
        headers = self._get_headers("application/vnd.spCampaign.v3+json")
        return self._request_api(
            "POST",
            url,
            headers,
            payload,
        )

    def list_ad_groups(
        self,
        campaign_ids: list | str = [],
        states: list[StateValue] = ["ENABLED", "PAUSED", "ARCHIVED"],
        include_extended_data_fields: bool = False,
        name_contains: list | str = [""],
    ) -> list:
        """
        Method to list ad groups.

        Args:
            campaign_ids (list | str, optional): The ids of the campaigns the ad groups belong to. Defaults to [].
            states (list, optional): The states of the ad groups to be listed. Defaults to ["ENABLED", "PAUSED", "ARCHIVED"].
            include_extended_data_fields (bool, optional): Whether to include extended data fields. Defaults to False.
            name_contains (list | str, optional): The strings the ad group names should contain. Defaults to [""].

        Returns:
            list: The list of ad groups.
        """
        campaign_ids = self._to_list(campaign_ids)
        name_contains = self._to_list(name_contains)

        url = f"{self.base_url}/sp/adGroups/list"
        payload = {
            "campaignIdFilter": {"include": campaign_ids},
            "stateFilter": {"include": states},
            "includeExtendedDataFields": include_extended_data_fields,
            "nameFilter": {
                "queryTermMatchType": "BROAD_MATCH",
                "include": name_contains,
            },
        }
        headers = self._get_headers("application/vnd.spAdGroup.v3+json")
        return self._paginate("POST", url, headers, payload, "adGroups")

    def create_ad_groups(
        self,
        ad_groups: list | dict,
    ) -> dict:
        """
        Method to create ad groups.

        Args:
            ad_groups (list | dict): The ad groups to be created.
            For more information on the structure of the ad groups, see
            https://advertising.amazon.com/API/docs/en-us/sponsored-products/3-0/openapi/prod#tag/Ad-groups/operation/CreateSponsoredProductsAdGroups

        Returns:
            dict: The response from the API.
        """
        ad_groups = self._to_list(ad_groups)

        url = f"{self.base_url}/sp/adGroups"
        payload = {
            "adGroups": ad_groups,
        }
        headers = self._get_headers("application/vnd.spAdGroup.v3+json")
        return self._request_api(
            "POST",
            url,
            headers,
            payload,
        )

    def update_ad_groups(
        self,
        ad_groups: list | dict,
    ) -> dict:
        """
        Method to update ad groups.

        Args:
            ad_groups (list | dict): The ad groups to be updated.
            For more information on the structure of the ad groups, see
            https://advertising.amazon.com/API/docs/en-us/sponsored-products/3-0/openapi/prod#tag/Ad-groups/operation/UpdateSponsoredProductsAdGroups

        Returns:
            dict: The response from the API.
        """
        ad_groups = self._to_list(ad_groups)

        url = f"{self.base_url}/sp/adGroups"
        payload = {
            "adGroups": ad_groups,
        }
        headers = self._get_headers("application/vnd.spAdGroup.v3+json")
        return self._request_api(
            "PUT",
            url,
            headers,
            payload,
        )

    def delete_ad_groups(
        self,
        ad_group_ids: list | str,
    ) -> dict:
        """
        Method to delete ad groups.

        Args:
            ad_group_ids (list | str): The ids of the ad groups to be deleted.

        Returns:
            dict: The response from the API.
        """
        ad_group_ids = self._to_list(ad_group_ids)

        url = f"{self.base_url}/sp/adGroups/delete"
        payload = {
            "adGroupIdFilter": {
                "include": ad_group_ids,
            }
        }
        headers = self._get_headers("application/vnd.spAdGroup.v3+json")
        return self._request_api(
            "POST",
            url,
            headers,
            payload,
        )

    def list_product_ads(
        self,
        campaign_ids: list | str = [],
        ad_group_ids: list | str = [],
        states: list[StateValue] = ["ENABLED", "PAUSED", "ARCHIVED"],
        include_extended_data_fields: bool = False,
    ) -> list:
        """
        Method to list product ads.

        Args:
            campaign_ids (list | str, optional): The ids of the campaigns the product ads belong to. Defaults to [].
            ad_group_ids (list | str, optional): The ids of the ad groups the product ads belong to. Defaults to [].
            states (list, optional): The states of the product ads to be listed. Defaults to ["ENABLED", "PAUSED", "ARCHIVED"].
            include_extended_data_fields (bool, optional): Whether to include extended data fields. Defaults to False.

        Returns:
            list: The list of product ads.
        """
        campaign_ids = self._to_list(campaign_ids)
        ad_group_ids = self._to_list(ad_group_ids)

        url = f"{self.base_url}/sp/productAds/list"
        payload = {
            "campaignIdFilter": {"include": campaign_ids},
            "adGroupIdFilter": {"include": ad_group_ids},
            "stateFilter": {"include": states},
            "includeExtendedDataFields": include_extended_data_fields,
        }
        headers = self._get_headers("application/vnd.spProductAd.v3+json")
        return self._paginate("POST", url, headers, payload, "productAds")

    def create_product_ads(
        self,
        product_ads: list | dict,
    ) -> dict:
        """
        Method to create product ads.

        Args:
            product_ads (list | dict): The product ads to be created.
            For more information on the structure of the product ads, see
            https://advertising.amazon.com/API/docs/en-us/sponsored-products/3-0/openapi/prod#tag/Product-ads/operation/CreateSponsoredProductsProductAds

        Returns:
            dict: The response from the API.
        """
        product_ads = self._to_list(product_ads)

        url = f"{self.base_url}/sp/productAds"
        payload = {
            "productAds": product_ads,
        }
        headers = self._get_headers("application/vnd.spProductAd.v3+json")
        return self._request_api(
            "POST",
            url,
            headers,
            payload,
        )

    def update_product_ads(
        self,
        product_ads: list | dict,
    ) -> dict:
        """
        Method to update product ads.

        Args:
            product_ads (list | dict): The product ads to be updated.
            For more information on the structure of the product ads, see
            https://advertising.amazon.com/API/docs/en-us/sponsored-products/3-0/openapi/prod#tag/Product-ads/operation/UpdateSponsoredProductsProductAds

        Returns:
            dict: The response from the API.
        """
        product_ads = self._to_list(product_ads)

        url = f"{self.base_url}/sp/productAds"
        payload = {
            "productAds": product_ads,
        }
        headers = self._get_headers("application/vnd.spProductAd.v3+json")
        return self._request_api(
            "PUT",
            url,
            headers,
            payload,
        )

    def delete_product_ads(
        self,
        product_ad_ids: list | str,
    ) -> dict:
        """
        Method to delete product ads.

        Args:
            product_ad_ids (list | str): The ids of the product ads to be deleted.

        Returns:
            dict: The response from the API.
        """
        product_ad_ids = self._to_list(product_ad_ids)

        url = f"{self.base_url}/sp/productAds/delete"
        payload = {
            "adIdFilter": {
                "include": product_ad_ids,
            }
        }
        headers = self._get_headers("application/vnd.spProductAd.v3+json")
        return self._request_api(
            "POST",
            url,
            headers,
            payload,
        )

    def list_keywords(
        self,
        campaign_ids: list | str = [],
        ad_group_ids: list | str = [],
        states: list[StateValue] = ["ENABLED", "PAUSED", "ARCHIVED"],
        match_types: list[MatchTypeValue] = ["BROAD", "EXACT", "OTHER", "PHRASE"],
        include_extended_data_fields: bool = False,
    ) -> list:
        """
        Method to list keywords.

        Args:
            campaign_ids (list | str, optional): The ids of the campaigns the keywords belong to. Defaults to [].
            ad_group_ids (list | str, optional): The ids of the ad groups the keywords belong to. Defaults to [].
            states (list, optional): The states of the keywords to be listed. Defaults to ["ENABLED", "PAUSED", "ARCHIVED"].
            match_types (list, optional): The match types of the keywords to be listed. Defaults to ["BROAD", "EXACT", "OTHER", "PHRASE"].
            include_extended_data_fields (bool, optional): Whether to include extended data fields. Defaults to False.

        Returns:
            list: The list of keywords.
        """
        campaign_ids = self._to_list(campaign_ids)
        ad_group_ids = self._to_list(ad_group_ids)

        url = f"{self.base_url}/sp/keywords/list"
        payload = {
            "campaignIdFilter": {"include": campaign_ids},
            "adGroupIdFilter": {"include": ad_group_ids},
            "stateFilter": {"include": states},
            "matchTypeFilter": match_types,
            "includeExtendedDataFields": include_extended_data_fields,
        }
        headers = self._get_headers("application/vnd.spKeyword.v3+json")
        return self._paginate("POST", url, headers, payload, "keywords")

    def create_keywords(
        self,
        keywords: list | dict,
    ) -> dict:
        """
        Method to create keywords.

        Args:
            keywords (list | dict): The keywords to be created.
            For more information on the structure of the keywords, see
            https://advertising.amazon.com/API/docs/en-us/sponsored-products/3-0/openapi/prod#tag/Keywords/operation/CreateSponsoredProductsKeywords

        Returns:
            dict: The response from the API.
        """
        keywords = self._to_list(keywords)

        url = f"{self.base_url}/sp/keywords"
        payload = {
            "keywords": keywords,
        }
        headers = self._get_headers("application/vnd.spKeyword.v3+json")
        return self._request_api(
            "POST",
            url,
            headers,
            payload,
        )

    def update_keywords(
        self,
        keywords: list | dict,
    ) -> dict:
        """
        Method to update keywords.

        Args:
            keywords (list | dict): The keywords to be updated.
            For more information on the structure of the keywords, see
            https://advertising.amazon.com/API/docs/en-us/sponsored-products/3-0/openapi/prod#tag/Keywords/operation/UpdateSponsoredProductsKeywords

        Returns:
            dict: The response from the API.
        """
        keywords = self._to_list(keywords)

        url = f"{self.base_url}/sp/keywords"
        payload = {
            "keywords": keywords,
        }
        headers = self._get_headers("application/vnd.spKeyword.v3+json")
        return self._request_api(
            "PUT",
            url,
            headers,
            payload,
        )

    def delete_keywords(
        self,
        keyword_ids: list | str,
    ) -> dict:
        """
        Method to delete keywords.

        Args:
            keyword_ids (list | str): The ids of the keywords to be deleted.

        Returns:
            dict: The response from the API.
        """
        keyword_ids = self._to_list(keyword_ids)

        url = f"{self.base_url}/sp/keywords/delete"
        payload = {
            "keywordIdFilter": {
                "include": keyword_ids,
            }
        }
        headers = self._get_headers("application/vnd.spKeyword.v3+json")
        return self._request_api(
            "POST",
            url,
            headers,
            payload,
        )

    def list_negative_keywords(
        self,
        campaign_ids: list | str = [],
        ad_group_ids: list | str = [],
        states: list[StateValue] = ["ENABLED", "PAUSED", "ARCHIVED"],
        include_extended_data_fields: bool = False,
    ) -> list:
        """
        Method to list negative keywords.

        Args:
            campaign_ids (list | str, optional): The ids of the campaigns the negative keywords belong to. Defaults to [].
            ad_group_ids (list | str, optional): The ids of the ad groups the negative keywords belong to. Defaults to [].
            states (list, optional): The states of the negative keywords to be listed. Defaults to ["ENABLED", "PAUSED", "ARCHIVED"].
            include_extended_data_fields (bool, optional): Whether to include extended data fields. Defaults to False.

        Returns:
            list: The list of negative keywords.
        """
        campaign_ids = self._to_list(campaign_ids)
        ad_group_ids = self._to_list(ad_group_ids)

        url = f"{self.base_url}/sp/negativeKeywords/list"
        payload = {
            "campaignIdFilter": {"include": campaign_ids},
            "adGroupIdFilter": {"include": ad_group_ids},
            "stateFilter": {"include": states},
            "includeExtendedDataFields": include_extended_data_fields,
        }
        headers = self._get_headers("application/vnd.spNegativeKeyword.v3+json")
        return self._paginate("POST", url, headers, payload, "negativeKeywords")

    def create_negative_keywords(
        self,
        negative_keywords: list | dict,
    ) -> dict:
        """
        Method to create negative keywords.

        Args:
            negative_keywords (list | dict): The negative keywords to be created.
            For more information on the structure of the negative keywords, see
            https://advertising.amazon.com/API/docs/en-us/sponsored-products/3-0/openapi/prod#tag/Negative-keywords/operation/CreateSponsoredProductsNegativeKeywords

        Returns:
            dict: The response from the API.
        """
        negative_keywords = self._to_list(negative_keywords)

        url = f"{self.base_url}/sp/negativeKeywords"
        payload = {
            "negativeKeywords": negative_keywords,
        }
        headers = self._get_headers("application/vnd.spNegativeKeyword.v3+json")
        return self._request_api(
            "POST",
            url,
            headers,
            payload,
        )

    def update_negative_keywords(
        self,
        negative_keywords: list | dict,
    ) -> dict:
        """
        Method to update negative keywords.

        Args:
            negative_keywords (list | dict): The negative keywords to be updated.
            For more information on the structure of the negative keywords, see
            https://advertising.amazon.com/API/docs/en-us/sponsored-products/3-0/openapi/prod#tag/Negative-keywords/operation/UpdateSponsoredProductsNegativeKeywords

        Returns:
            dict: The response from the API.
        """
        negative_keywords = self._to_list(negative_keywords)

        url = f"{self.base_url}/sp/negativeKeywords"
        payload = {
            "negativeKeywords": negative_keywords,
        }
        headers = self._get_headers("application/vnd.spNegativeKeyword.v3+json")
        return self._request_api(
            "PUT",
            url,
            headers,
            payload,
        )

    def delete_negative_keywords(
        self,
        negative_keyword_ids: list | str,
    ) -> dict:
        """
        Method to delete negative keywords.

        Args:
            negative_keyword_ids (list | str): The ids of the negative keywords to be deleted.

        Returns:
            dict: The response from the API.
        """
        negative_keyword_ids = self._to_list(negative_keyword_ids)

        url = f"{self.base_url}/sp/negativeKeywords/delete"
        payload = {
            "negativeKeywordIdFilter": {
                "include": negative_keyword_ids,
            }
        }
        headers = self._get_headers("application/vnd.spNegativeKeyword.v3+json")
        return self._request_api(
            "POST",
            url,
            headers,
            payload,
        )

    def list_campaign_negative_keywords(
        self,
        campaign_ids: list | str = [],
        states: list[StateValue] = ["ENABLED", "PAUSED", "ARCHIVED"],
        include_extended_data_fields: bool = False,
    ) -> list:
        """
        Method to list campaign negative keywords.

        Args:
            campaign_ids (list | str, optional): The ids of the campaigns the campaign negative keywords belong to. Defaults to [].
            states (list, optional): The states of the campaign negative keywords to be listed. Defaults to ["ENABLED", "PAUSED", "ARCHIVED"].
            include_extended_data_fields (bool, optional): Whether to include extended data fields. Defaults to False.

        Returns:
            list: The list of campaign negative keywords.
        """
        campaign_ids = self._to_list(campaign_ids)

        url = f"{self.base_url}/sp/campaignNegativeKeywords/list"
        payload = {
            "campaignIdFilter": {"include": campaign_ids},
            "stateFilter": {"include": states},
            "includeExtendedDataFields": include_extended_data_fields,
        }
        headers = self._get_headers("application/vnd.spCampaignNegativeKeyword.v3+json")
        return self._paginate("POST", url, headers, payload, "campaignNegativeKeywords")

    def create_campaign_negative_keywords(
        self,
        negative_keywords: list | dict,
    ) -> dict:
        """
        Method to create campaign negative keywords.

        Args:
            negative_keywords (list | dict): The campaign negative keywords to be created.
            For more information on the structure of the negative keywords, see
            https://advertising.amazon.com/API/docs/en-us/sponsored-products/3-0/openapi/prod#tag/Campaign-negative-keywords/operation/CreateSponsoredProductsCampaignNegativeKeywords

        Returns:
            dict: The response from the API.
        """
        negative_keywords = self._to_list(negative_keywords)

        url = f"{self.base_url}/sp/campaignNegativeKeywords"
        payload = {
            "campaignNegativeKeywords": negative_keywords,
        }
        headers = self._get_headers("application/vnd.spCampaignNegativeKeyword.v3+json")
        return self._request_api(
            "POST",
            url,
            headers,
            payload,
        )

    def update_campaign_negative_keywords(
        self,
        negative_keywords: list | dict,
    ) -> dict:
        """
        Method to update campaign negative keywords.

        Args:
            negative_keywords (list | dict): The campaign negative keywords to be updated.
            For more information on the structure of the negative keywords, see
            https://advertising.amazon.com/API/docs/en-us/sponsored-products/3-0/openapi/prod#tag/Campaign-negative-keywords/operation/UpdateSponsoredProductsCampaignNegativeKeywords

        Returns:
            dict: The response from the API.
        """
        negative_keywords = self._to_list(negative_keywords)

        url = f"{self.base_url}/sp/campaignNegativeKeywords"
        payload = {
            "campaignNegativeKeywords": negative_keywords,
        }
        headers = self._get_headers("application/vnd.spCampaignNegativeKeyword.v3+json")
        return self._request_api(
            "PUT",
            url,
            headers,
            payload,
        )

    def delete_campaign_negative_keywords(
        self,
        negative_keyword_ids: list | str,
    ) -> dict:
        """
        Method to delete campaign negative keywords.

        Args:
            negative_keyword_ids (list | str): The ids of the campaign negative keywords to be deleted.

        Returns:
            dict: The response from the API.
        """
        negative_keyword_ids = self._to_list(negative_keyword_ids)

        url = f"{self.base_url}/sp/campaignNegativeKeywords/delete"
        payload = {
            "campaignNegativeKeywordIdFilter": {
                "include": negative_keyword_ids,
            }
        }
        headers = self._get_headers("application/vnd.spCampaignNegativeKeyword.v3+json")
        return self._request_api(
            "POST",
            url,
            headers,
            payload,
        )

    def list_targeting_clauses(
        self,
        campaign_ids: list | str = [],
        ad_group_ids: list | str = [],
        states: list[StateValue] = ["ENABLED", "PAUSED", "ARCHIVED"],
        include_extended_data_fields: bool = False,
    ) -> list:
        """
        Method to list targeting clauses.

        Args:
            campaign_ids (list | str, optional): The ids of the campaigns the targeting clauses belong to. Defaults to [].
            ad_group_ids (list | str, optional): The ids of the ad groups the targeting clauses belong to. Defaults to [].
            states (list, optional): The states of the targeting clauses to be listed. Defaults to ["ENABLED", "PAUSED", "ARCHIVED"].
            include_extended_data_fields (bool, optional): Whether to include extended data fields. Defaults to False.

        Returns:
            list: The list of targeting clauses.
        """
        campaign_ids = self._to_list(campaign_ids)
        ad_group_ids = self._to_list(ad_group_ids)

        url = f"{self.base_url}/sp/targets/list"
        payload = {
            "campaignIdFilter": {"include": campaign_ids},
            "adGroupIdFilter": {"include": ad_group_ids},
            "stateFilter": {"include": states},
            "includeExtendedDataFields": include_extended_data_fields,
        }
        headers = self._get_headers("application/vnd.spTargetingClause.v3+json")
        return self._paginate("POST", url, headers, payload, "targetingClauses")

    def create_targeting_clauses(
        self,
        targeting_clauses: list | dict,
    ) -> dict:
        """
        Method to create targeting clauses.

        Args:
            targeting_clauses (list | dict): The targeting clauses to be created.
            For more information on the structure of the targeting clauses, see
            https://advertising.amazon.com/API/docs/en-us/sponsored-products/3-0/openapi/prod#tag/Targeting-clauses/operation/CreateSponsoredProductsTargetingClauses

        Returns:
            dict: The response from the API.
        """
        targeting_clauses = self._to_list(targeting_clauses)

        url = f"{self.base_url}/sp/targets"
        payload = {
            "targetingClauses": targeting_clauses,
        }
        headers = self._get_headers("application/vnd.spTargetingClause.v3+json")
        return self._request_api(
            "POST",
            url,
            headers,
            payload,
        )

    def update_targeting_clauses(
        self,
        targeting_clauses: list | dict,
    ) -> dict:
        """
        Method to update targeting clauses.

        Args:
            targeting_clauses (list | dict): The targeting clauses to be updated.
            For more information on the structure of the targeting clauses, see
            https://advertising.amazon.com/API/docs/en-us/sponsored-products/3-0/openapi/prod#tag/Targeting-clauses/operation/UpdateSponsoredProductsTargetingClauses

        Returns:
            dict: The response from the API.
        """
        targeting_clauses = self._to_list(targeting_clauses)

        url = f"{self.base_url}/sp/targets"
        payload = {
            "targetingClauses": targeting_clauses,
        }
        headers = self._get_headers("application/vnd.spTargetingClause.v3+json")
        return self._request_api(
            "PUT",
            url,
            headers,
            payload,
        )

    def delete_targeting_clauses(
        self,
        targeting_clause_ids: list | str,
    ) -> dict:
        """
        Method to delete targeting clauses.

        Args:
            targeting_clause_ids (list | str): The ids of the targeting clauses to be deleted.

        Returns:
            dict: The response from the API.
        """
        targeting_clause_ids = self._to_list(targeting_clause_ids)

        url = f"{self.base_url}/sp/targets/delete"
        payload = {
            "targetIdFilter": {
                "include": targeting_clause_ids,
            }
        }
        headers = self._get_headers("application/vnd.spTargetingClause.v3+json")
        return self._request_api(
            "POST",
            url,
            headers,
            payload,
        )

    def get_keyword_recommendations(
        self,
        campaign_id: str,
        ad_group_id: str,
        targets: list,
    ) -> dict:
        """
        Method to get keyword recommendations.

        Args:
            campaign_id (str): The id of the campaign.
            ad_group_id (str): The id of the ad group.
            targets (list): The targets for which to get keyword recommendations.
            For more information on the structure of the targets, see
            https://advertising.amazon.com/API/docs/en-us/sponsored-products/3-0/openapi/prod#tag/Keyword-Targets/operation/getRankedKeywordRecommendation

        Returns:
            dict: The response from the API.
        """
        url = f"{self.base_url}/sp/targets/keywords/recommendations"
        payload = {
            "recommendationType": "KEYWORDS_FOR_ADGROUP",
            "campaignId": campaign_id,
            "adGroupId": ad_group_id,
            "targets": targets,
            "maxRecommendations": 0,  # Set it to 0 if you only want to rank user-defined keywords
        }
        headers = self._get_headers("application/vnd.spkeywordsrecommendation.v4+json")
        return self._request_api(
            "POST",
            url,
            headers,
            payload,
        )

    def get_bid_recommendations_for_ad_groups(
        self,
        campaign_id: str,
        ad_group_id: str,
        targeting_expressions: list = [
            {"type": "CLOSE_MATCH"},
            {"type": "LOOSE_MATCH"},
            {"type": "SUBSTITUTES"},
            {"type": "COMPLEMENTS"},
        ],
    ) -> dict:
        """
        Method to get bid recommendations for ad groups. It supports keyword, auto and product targets.
        The targeting expressions of the method default to recommendations for auto campaigns.
        NOTE: Despite the plural in its name (taken from the API documentation), the method handles one ad group per call.

        Args:
            campaign_id (str): The id of the campaign.
            ad_group_id (str): The id of the ad group.
            targeting_expressions (list, optional): The targeting expressions for which to get bid recommendations. Defaults to [{"type": "CLOSE_MATCH"}, {"type": "LOOSE_MATCH"}, {"type": "SUBSTITUTES"}, {"type": "COMPLEMENTS"}].
            For more information on the structure of the targeting expressions, see
            https://advertising.amazon.com/API/docs/en-us/sponsored-products/3-0/openapi/prod#tag/Theme-based-bid-recommendations/operation/GetThemeBasedBidRecommendationForAdGroup_v1

        Returns:
            dict: The response from the API.
        """
        url = f"{self.base_url}/sp/targets/bid/recommendations"
        payload = {
            "targetingExpressions": targeting_expressions,
            "campaignId": campaign_id,
            "recommendationType": "BIDS_FOR_EXISTING_AD_GROUP",
            "adGroupId": ad_group_id,
        }
        headers = self._get_headers(
            "application/vnd.spthemebasedbidrecommendation.v4+json"
        )
        return self._request_api(
            "POST",
            url,
            headers,
            payload,
        )

    def create_report(
        self,
        report: Report,
    ) -> dict:
        """
        Method to create a report.

        Args:
            report (Report): The report to be created as an object of one of the classes in report_types.py.
            For more information on the structure of the reports, see
            https://advertising.amazon.com/API/docs/en-us/offline-report-prod-3p
            and
            https://advertising.amazon.com/API/docs/en-us/guides/reporting/v3/report-types#tag/Asynchronous-Reports/operation/createAsyncReport

        Returns:
            dict: The response from the API. It contains the report id.
        """
        url = f"{self.base_url}/reporting/reports"
        payload = {
            "name": "Report",
            "startDate": report.start_date,
            "endDate": report.end_date,
            "configuration": {
                "adProduct": "SPONSORED_PRODUCTS",
                "groupBy": report.group_by,
                "columns": report.metrics,
                "reportTypeId": report.report_type_id,
                "timeUnit": "SUMMARY",
                "format": "GZIP_JSON",
            },
        }
        headers = self._get_headers("application/vnd.createasyncreportrequest.v3+json")
        return self._request_api(
            "POST",
            url,
            headers,
            payload,
        )

    def get_report(
        self,
        report_request: dict | str,
    ) -> dict:
        """
        Method to retrieve a report.

        Args:
            report_request (dict | str): The report request containing the
                report id, or the report id itself.

        Returns:
            dict: The report status and data. Data is None until the report is
                completed.
        """
        if isinstance(report_request, dict):
            report_id = report_request["reportId"]
        else:
            report_id = report_request
        url = f"{self.base_url}/reporting/reports/{report_id}"
        headers = self._get_headers("application/vnd.advertisingReport+json")
        res = httpx.request("GET", url, headers=headers)
        if res.status_code == 401:
            self.refresh_access_token()
            headers = self._get_headers(headers["Content-Type"])
            res = httpx.request("GET", url, headers=headers)
        if res.status_code != 200:
            raise Exception(res.text)

        response = res.json()
        status = response["status"]
        data = None
        if status == "COMPLETED":
            download = httpx.request("GET", response["url"])
            download.raise_for_status()
            data = json.loads(gzip.decompress(download.content))

        return {"status": status, "data": data}
