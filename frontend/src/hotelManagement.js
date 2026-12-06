export const HOTEL_PAGE_SIZE = 10

export function hotelPage(hotels, search, page) {
  const query = search.trim().toLocaleLowerCase()
  const matching = hotels.filter(hotel => [hotel.name, hotel.location, hotel.owner_name].some(value => value?.toLocaleLowerCase().includes(query)))
  const pages = Math.max(1, Math.ceil(matching.length / HOTEL_PAGE_SIZE))
  const currentPage = Math.max(1, Math.min(page, pages))
  return { query, count: matching.length, pages, currentPage, visible: matching.slice((currentPage - 1) * HOTEL_PAGE_SIZE, currentPage * HOTEL_PAGE_SIZE) }
}
