import math
from datetime import date, datetime

class HijriConverter:
    """
    Tabular Islamic Calendar Converter.
    Based on the standard 30-year cycle.
    Leap years: 2, 5, 7, 10, 13, 16, 18, 21, 24, 26, 29.
    """
    
    HIJRI_EPOCH = 1948439.5  # Julian Day for 1 Muharram 1 AH
    
    @staticmethod
    def is_leap_year(year):
        """Check if Hijri year is a leap year (355 days)."""
        return ((11 * year + 14) % 30) < 11

    @staticmethod
    def gregorian_to_jd(year, month, day):
        """Convert Gregorian date to Julian Day."""
        if month <= 2:
            year -= 1
            month += 12
        
        a = math.floor(year / 100)
        b = 2 - a + math.floor(a / 4)
        
        jd = math.floor(365.25 * (year + 4716)) + math.floor(30.6001 * (month + 1)) + day + b - 1524.5
        return jd

    @staticmethod
    def jd_to_hijri(jd):
        """Convert Julian Day to Hijri date."""
        jd = math.floor(jd) + 0.5
        days_since_epoch = jd - HijriConverter.HIJRI_EPOCH
        
        # Calculate cycles of 30 years (10631 days)
        cycles = math.floor(days_since_epoch / 10631)
        remaining_days = days_since_epoch % 10631
        
        # Calculate years within the cycle
        year_in_cycle = math.floor((30 * remaining_days + 10646) / 10631.25)
        
        # Adjust year if it's the end of a cycle
        year = int(cycles * 30 + year_in_cycle)
        
        # Find the day of the year
        # First calculate JD of the start of this year
        # This part is a bit tricky, let's use a simpler approach for day and month
        
        # Re-calculate year start JD to find month and day
        def get_year_start_jd(h_year):
            # Years are 1-indexed for logic
            y = h_year - 1
            return math.floor(y * 354 + math.floor((11 * y + 14) / 30) + HijriConverter.HIJRI_EPOCH)
        
        year_start = get_year_start_jd(year)
        if year_start > jd:
            year -= 1
            year_start = get_year_start_jd(year)
            
        day_of_year = math.floor(jd - year_start) + 1
        
        # Month lengths: 30, 29, 30, 29, 30, 29, 30, 29, 30, 29, 30, (29 or 30)
        # Even months are 29, odd are 30 (except 12th in leap year)
        
        month = 1
        while month <= 12:
            if month % 2 == 1:
                m_len = 30
            else:
                m_len = 29
            
            if month == 12 and HijriConverter.is_leap_year(year):
                m_len = 30
                
            if day_of_year <= m_len:
                break
            
            day_of_year -= m_len
            month += 1
            
        return int(year), int(month), int(day_of_year)

    @classmethod
    def convert_gregorian_to_hijri(cls, year, month, day):
        jd = cls.gregorian_to_jd(year, month, day)
        return cls.jd_to_hijri(jd)

    @classmethod
    def hijri_to_jd(cls, year, month, day):
        """Convert Hijri date to Julian Day."""
        y = year - 1
        jd = math.floor(y * 354 + math.floor((11 * y + 14) / 30) + (month - 1) * 29.5 + 0.5) + day + cls.HIJRI_EPOCH - 1
        # Correction for month lengths
        # Months 1, 3, 5, 7, 9, 11 are 30 days
        # Months 2, 4, 6, 8, 10 are 29 days
        # The (month - 1) * 29.5 + 0.5 logic usually works but let's be explicit
        
        jd_explicit = math.floor((year - 1) * 354 + math.floor((11 * (year - 1) + 14) / 30) + HijriConverter.HIJRI_EPOCH)
        for m in range(1, month):
            if m % 2 == 1:
                jd_explicit += 30
            else:
                jd_explicit += 29
        jd_explicit += day - 1
        return jd_explicit + 0.5

    @staticmethod
    def jd_to_gregorian(jd):
        """Convert Julian Day to Gregorian date."""
        jd = jd + 0.5
        z = math.floor(jd)
        f = jd - z
        
        if z < 2299161:
            a = z
        else:
            alpha = math.floor((z - 1867216.25) / 36524.25)
            a = z + 1 + alpha - math.floor(alpha / 4)
            
        b = a + 1524
        c = math.floor((b - 122.1) / 365.25)
        d = math.floor(365.25 * c)
        e = math.floor((b - d) / 30.6001)
        
        day = b - d - math.floor(30.6001 * e) + f
        if e < 14:
            month = e - 1
        else:
            month = e - 13
            
        if month > 2:
            year = c - 4716
        else:
            year = c - 4715
            
        return int(year), int(month), int(day)

    @classmethod
    def convert_hijri_to_gregorian(cls, year, month, day):
        jd = cls.hijri_to_jd(year, month, day)
        return cls.jd_to_gregorian(jd)
